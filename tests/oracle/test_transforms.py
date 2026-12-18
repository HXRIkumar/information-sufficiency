"""Tests for the decision-application transforms (E-1): completeness + leakage."""

from __future__ import annotations

import numpy as np
import pytest

from aura_proto.common.schemas import Arm, DecisionType
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.instances.decisions import CANONICAL_A_T
from aura_proto.oracle.leakage import Fold, LeakageGuard, view_for
from aura_proto.oracle.transforms import build_transform, has_transform


def test_every_canonical_label_has_a_transform() -> None:
    # Completeness: the registry covers the entire frozen A_t taxonomy.
    for decision_type, labels in CANONICAL_A_T.items():
        for label in labels:
            assert has_transform(decision_type, label), f"missing {decision_type}/{label}"
            assert build_transform(decision_type, label) is not None


def test_unknown_transform_raises() -> None:
    with pytest.raises(KeyError, match="no transform"):
        build_transform(DecisionType.TRANSFORM, "nonexistent")


def _numeric_dataset() -> Dataset:
    # Train rows (0..3) and test rows (4,5); train mean of x over present = 40.
    meta = DatasetMetadata(
        dataset_id="d",
        name="d",
        arm=Arm.SYNTHETIC,
        n_rows=6,
        columns=(ColumnSpec(name="x", dtype="float"),),
    )
    return Dataset(meta, InMemorySource({"x": (10.0, 10.0, None, 100.0, 100.0, None)}))


def test_mean_impute_uses_train_statistic_on_held_out() -> None:
    ds = _numeric_dataset()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    train_view, test_view = LeakageGuard().views(ds, fold)
    t = build_transform(DecisionType.IMPUTATION, "mean")
    state = t.fit(train_view, "x")
    assert state == pytest.approx(40.0)  # mean of {10,10,100}, NOT full/test
    out = t.apply(state, test_view, "x")
    assert out.shape == (2, 1)
    assert out[1, 0] == pytest.approx(40.0)  # test row 5 (missing) filled with TRAIN mean


def test_drop_column_produces_zero_columns() -> None:
    ds = _numeric_dataset()
    view = view_for(ds, (0, 1, 2, 3, 4, 5))
    t = build_transform(DecisionType.IMPUTATION, "drop_column")
    out = t.apply(t.fit(view, "x"), view, "x")
    assert out.shape == (6, 0)


def test_drop_rows_masks_missing_rows() -> None:
    ds = _numeric_dataset()
    view = view_for(ds, (0, 1, 2, 3, 4, 5))
    t = build_transform(DecisionType.IMPUTATION, "drop_rows")
    mask = t.row_mask(t.fit(view, "x"), view, "x")
    assert list(mask) == [True, True, False, True, True, False]  # rows 2,5 missing dropped


def test_standardize_centers_train() -> None:
    ds = _numeric_dataset()
    view = view_for(ds, (0, 1, 3, 4))  # present numeric rows
    t = build_transform(DecisionType.TRANSFORM, "standardize")
    state = t.fit(view, "x")
    out = t.apply(state, view, "x")
    assert out.mean() == pytest.approx(0.0, abs=1e-9)


def test_log_is_finite_on_positive_input() -> None:
    meta = DatasetMetadata(
        dataset_id="p",
        name="p",
        arm=Arm.SYNTHETIC,
        n_rows=4,
        columns=(ColumnSpec(name="v", dtype="float"),),
    )
    ds = Dataset(meta, InMemorySource({"v": (1.0, 10.0, 100.0, 1000.0)}))
    view = view_for(ds, (0, 1, 2, 3))
    t = build_transform(DecisionType.TRANSFORM, "log")
    out = t.apply(t.fit(view, "v"), view, "v")
    assert np.all(np.isfinite(out))
    assert out[3, 0] > out[0, 0]  # monotonic


def _categorical_dataset() -> Dataset:
    meta = DatasetMetadata(
        dataset_id="c",
        name="c",
        arm=Arm.SYNTHETIC,
        n_rows=6,
        target="y",
        columns=(
            ColumnSpec(name="g", dtype="str", logical_type="categorical"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )
    return Dataset(
        meta, InMemorySource({"g": ("A", "A", "B", "B", "C", "C"), "y": (0, 0, 1, 1, 0, 1)})
    )


def test_one_hot_dims_from_train_only() -> None:
    ds = _categorical_dataset()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))  # train has A,B; test has C (unseen)
    train_view, test_view = LeakageGuard().views(ds, fold)
    t = build_transform(DecisionType.ENCODING, "one_hot")
    state = t.fit(train_view, "g")
    train_out = t.apply(state, train_view, "g")
    test_out = t.apply(state, test_view, "g")
    assert train_out.shape[1] == 2  # only A, B seen in train
    assert test_out.shape[1] == 2
    # Unseen category 'C' in test → all-zero row (handle_unknown='ignore').
    assert test_out.sum() == 0.0


def test_target_encoding_uses_train_target_only() -> None:
    ds = _categorical_dataset()
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    train_view, test_view = LeakageGuard().views(ds, fold)
    t = build_transform(DecisionType.ENCODING, "target")
    state = t.fit(train_view, "g", target="y")
    out = t.apply(state, test_view, "g")
    assert out.shape == (2, 1)
    # 'C' unseen in train → falls back to the train global mean (not test target).
    train_global_mean = 0.5  # train y = [0,0,1,1]
    assert out[0, 0] == pytest.approx(train_global_mean)


def test_target_encoding_requires_target() -> None:
    ds = _categorical_dataset()
    view = view_for(ds, (0, 1, 2, 3))
    t = build_transform(DecisionType.ENCODING, "target")
    with pytest.raises(ValueError, match="requires a target"):
        t.fit(view, "g", target=None)


def test_leave_as_numeric_degrades_on_non_numeric() -> None:
    # Non-numeric categorical "left as numeric" → constant (uninformative), not a crash.
    ds = _categorical_dataset()
    view = view_for(ds, (0, 1, 2, 3))
    t = build_transform(DecisionType.ENCODING, "leave_as_numeric")
    out = t.apply(t.fit(view, "g"), view, "g")
    assert out.shape == (4, 1)
    assert np.all(out == out[0, 0])  # all imputed to the same fallback value


_ALL_LABELS = [(dt, label) for dt, labels in CANONICAL_A_T.items() for label in labels]


def _mixed_dataset() -> Dataset:
    # x: numeric with missingness (train rows 0..6, test 7..9); h: numeric helper;
    # g: categorical; y: binary target with both classes in train.
    meta = DatasetMetadata(
        dataset_id="mix",
        name="mix",
        arm=Arm.SYNTHETIC,
        n_rows=10,
        target="y",
        columns=(
            ColumnSpec(name="x", dtype="float"),
            ColumnSpec(name="h", dtype="float"),
            ColumnSpec(name="g", dtype="str", logical_type="categorical"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )
    data = {
        "x": (1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, None, 9.0, 10.0),
        "h": (0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5),
        "g": ("A", "B", "A", "B", "A", "B", "A", "B", "A", "B"),
        "y": (0, 1, 0, 1, 0, 1, 0, 1, 0, 1),
    }
    return Dataset(meta, InMemorySource(data))


_TRAIN_TEST = Fold(index=0, train=(0, 1, 2, 3, 4, 5, 6), test=(7, 8, 9))
_ZERO_COL = {(DecisionType.IMPUTATION, "drop_column"), (DecisionType.TYPE_INFERENCE, "drop")}


@pytest.mark.parametrize(("decision_type", "label"), _ALL_LABELS)
def test_every_transform_fits_and_applies(decision_type: DecisionType, label: str) -> None:
    ds = _mixed_dataset()
    feature = "g" if decision_type is DecisionType.ENCODING else "x"
    train_view, test_view = LeakageGuard().views(ds, _TRAIN_TEST)
    transform = build_transform(decision_type, label)
    state = transform.fit(train_view, feature, target="y")
    out = transform.apply(state, test_view, feature)
    assert out.shape[0] == test_view.n_rows  # one row per test row
    if (decision_type, label) in _ZERO_COL:
        assert out.shape[1] == 0
    else:
        assert out.shape[1] >= 1
        assert np.all(np.isfinite(out))  # finite numeric output
    mask = transform.row_mask(state, test_view, feature)
    assert mask is None or mask.shape == (test_view.n_rows,)
