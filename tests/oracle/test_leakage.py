"""Leakage-guard tests (Oracle Design v1 U3 / V2) — the critical gate.

These verify train/test isolation structurally and behaviourally:
- folds are disjoint and cover all rows, deterministically;
- a :class:`DataView` exposes only its fold's rows;
- the guard fits a data-dependent step on train rows only and audits it;
- a fit that consumes non-train rows is detected (the leakage trap);
- a fitted transform applied to held-out rows reflects **train** statistics, not
  the held-out (or full) data — the substantive V2 leakage probe.

The concrete steps (a correct and a leaky mean-imputer) are test fixtures: the
guard ships only the isolation substrate, not decision-application steps.
"""

from __future__ import annotations

import statistics

import pytest

from aura_proto.common.schemas import Arm
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.oracle.leakage import (
    DataDependentStep,
    DataView,
    Fold,
    LeakageError,
    LeakageGuard,
    make_folds,
    view_for,
)

# --- fixtures -----------------------------------------------------------------


class MeanImputation(DataDependentStep):
    """Correct: fits the mean of a column from the TRAIN view only."""

    def __init__(self, column: str) -> None:
        self.column = column

    def fit(self, train: DataView) -> float:
        present = [v for v in train.column(self.column) if v is not None]
        return statistics.fmean(present) if present else 0.0

    def apply(self, state: float, view: DataView) -> dict[str, tuple]:
        filled = tuple(state if v is None else v for v in view.column(self.column))
        return {self.column: filled}


class LeakyImputation(DataDependentStep):
    """Leaky: ignores the train view and fits on a captured full table.

    Used only to exercise index auditing — the guard hands it the train view's
    indices, but a leaky pipeline that fit on more rows would surface here.
    """

    def __init__(self, column: str, full_values: tuple) -> None:
        self.column = column
        self.full_values = full_values

    def fit(self, train: DataView) -> float:
        present = [v for v in self.full_values if v is not None]  # leak: full data
        return statistics.fmean(present) if present else 0.0

    def apply(self, state: float, view: DataView) -> dict[str, tuple]:
        filled = tuple(state if v is None else v for v in view.column(self.column))
        return {self.column: filled}


def _dataset_with_missing() -> Dataset:
    # x is missing at rows 2 and 5; values chosen so train/test/full means differ.
    meta = DatasetMetadata(
        dataset_id="leak",
        name="leak",
        arm=Arm.SYNTHETIC,
        n_rows=6,
        columns=(ColumnSpec(name="x", dtype="float"),),
    )
    data = {"x": (10.0, 10.0, None, 100.0, 100.0, None)}
    return Dataset(meta, InMemorySource(data))


# --- folds --------------------------------------------------------------------


def test_make_folds_are_disjoint_and_cover_all_rows() -> None:
    folds = make_folds(10, k=5, seed=0)
    assert len(folds) == 5
    all_test: list[int] = []
    for fold in folds:
        assert set(fold.train).isdisjoint(fold.test)
        assert set(fold.train) | set(fold.test) == set(range(10))
        all_test.extend(fold.test)
    # Every row is a test row in exactly one fold.
    assert sorted(all_test) == list(range(10))


def test_make_folds_is_deterministic() -> None:
    assert make_folds(20, k=4, seed=7) == make_folds(20, k=4, seed=7)
    assert make_folds(20, k=4, seed=7) != make_folds(20, k=4, seed=8)


def test_make_folds_validates_k() -> None:
    with pytest.raises(ValueError, match="k must satisfy"):
        make_folds(5, k=1, seed=0)
    with pytest.raises(ValueError, match="k must satisfy"):
        make_folds(5, k=6, seed=0)
    with pytest.raises(ValueError, match="at least 2 rows"):
        make_folds(1, k=2, seed=0)


def test_fold_rejects_overlap_and_empty_test() -> None:
    with pytest.raises(ValueError, match="overlap"):
        Fold(index=0, train=(0, 1, 2), test=(2, 3))
    with pytest.raises(ValueError, match="non-empty test"):
        Fold(index=0, train=(0, 1), test=())
    with pytest.raises(ValueError, match="unique"):
        Fold(index=0, train=(0, 0, 1), test=(2,))


# --- views --------------------------------------------------------------------


def test_view_exposes_only_its_fold_rows() -> None:
    ds = _dataset_with_missing()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    guard = LeakageGuard()
    train_view, test_view = guard.views(ds, fold)
    assert train_view.row_indices == (0, 1, 2, 3)
    assert test_view.row_indices == (4, 5)
    assert train_view.n_rows == 4 and test_view.n_rows == 2
    # The train view physically contains only train rows' values.
    assert train_view.column("x") == (10.0, 10.0, None, 100.0)
    assert test_view.column("x") == (100.0, None)


def test_view_records_accessed_columns() -> None:
    ds = _dataset_with_missing()
    view = view_for(ds, (0, 1, 2))
    assert view.accessed_columns() == frozenset()
    view.column("x")
    assert view.accessed_columns() == frozenset({"x"})


def test_view_rejects_unknown_column() -> None:
    view = view_for(_dataset_with_missing(), (0, 1))
    with pytest.raises(KeyError, match="not in view"):
        view.column("nope")


# --- the guard: train-fold-only fitting --------------------------------------


def test_fit_apply_fits_on_train_rows_only() -> None:
    ds = _dataset_with_missing()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    guard = LeakageGuard()
    result = guard.fit_apply(MeanImputation("x"), ds, fold)
    # Train mean over present rows {10,10,100} = 40.
    assert result.state == pytest.approx(40.0)
    assert result.fit_row_indices == (0, 1, 2, 3)


def test_held_out_imputation_uses_train_mean_not_test_or_full() -> None:
    # The substantive V2 probe: the value imputed into the TEST fold must be the
    # TRAIN mean, never the test mean or the full-data mean.
    ds = _dataset_with_missing()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    guard = LeakageGuard()
    result = guard.fit_apply(MeanImputation("x"), ds, fold)

    train_mean = 40.0  # mean of {10, 10, 100}
    test_present_mean = 100.0  # mean of {100}
    full_mean = statistics.fmean([10.0, 10.0, 100.0, 100.0])  # 55.0

    imputed_test_value = result.test_output["x"][1]  # row 5 was missing
    assert imputed_test_value == pytest.approx(train_mean)
    assert imputed_test_value != pytest.approx(test_present_mean)
    assert imputed_test_value != pytest.approx(full_mean)


def test_audit_detects_fit_on_non_train_rows() -> None:
    # Simulate a leaky pipeline that fit using all rows: the guard must catch it.
    guard = LeakageGuard()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    with pytest.raises(LeakageError, match="isolation violated"):
        guard.audit(fold.all_indices, fold)  # all rows include test → leak


def test_audit_passes_for_train_subset() -> None:
    guard = LeakageGuard()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    guard.audit((0, 1, 2), fold)  # subset of train → no raise


def test_leaky_step_diverges_from_correct_on_held_out_values() -> None:
    # A step fit on full data produces the full-data mean; the guarded correct
    # step produces the train mean. The divergence is exactly the leakage signal.
    ds = _dataset_with_missing()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    guard = LeakageGuard()
    correct = guard.fit_apply(MeanImputation("x"), ds, fold)
    leaky = guard.fit_apply(LeakyImputation("x", ds.load()["x"]), ds, fold)
    assert correct.state == pytest.approx(40.0)  # train mean
    assert leaky.state == pytest.approx(55.0)  # full-data mean (leaked)
    assert correct.state != leaky.state


def test_assert_isolated_over_all_folds() -> None:
    ds = _dataset_with_missing()
    folds = make_folds(ds.metadata.n_rows, k=3, seed=0)
    report = LeakageGuard().assert_isolated(MeanImputation("x"), ds, folds)
    assert report.isolated is True
    assert report.n_folds == 3
    for fit_indices, fold in zip(report.fit_index_sets, folds, strict=True):
        assert set(fit_indices) <= set(fold.train)
