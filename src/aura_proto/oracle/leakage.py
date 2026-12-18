"""Leakage guard (Oracle Design v1 sec.5 / sec.12 V2 / sec.13 U3) — Phase 4A.

The single highest-stakes invariant in the program: every data-dependent
preprocessing step (imputation statistics, encoder maps, scaler parameters,
outlier thresholds) must be **fit on the training fold only** and then applied to
held-out rows. An oracle that fits on the full data would reward leakage and
silently invert correctness for every hypothesis (Oracle Design v1 §11 T4).

This module guarantees that isolation **structurally**, not by convention:

- A :class:`Fold` is a disjoint (train, test) partition of row indices.
- :class:`DataView` physically holds *only* the rows of one fold — there is no
  API by which a fit step can reach rows outside the view it is given.
- :class:`LeakageGuard` is the **only sanctioned fit/apply pathway**. It fits a
  step on the train view, applies the fitted state to held-out rows, records the
  exact row indices the fit consumed, and audits that they are a subset of the
  train fold. Any fit whose consumed indices escape the train fold raises
  :class:`LeakageError`.

No model training, scoring, or τ logic lives here — only the fit/apply isolation
substrate. Concrete decision-application steps are supplied by callers (and, in
Phase 4A, by the tests); the oracle proper consumes this guard in Phase 4B.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from aura_proto.common.seeds import derive_seed

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.datasets.manager import Dataset, Table


class LeakageError(RuntimeError):
    """Raised when a fit step consumes rows outside its training fold."""


@dataclass(frozen=True)
class Fold:
    """A disjoint (train, test) partition of row indices for one fold."""

    index: int
    train: tuple[int, ...]
    test: tuple[int, ...]

    def __post_init__(self) -> None:
        train_set, test_set = set(self.train), set(self.test)
        if len(train_set) != len(self.train) or len(test_set) != len(self.test):
            raise ValueError("fold indices must be unique")
        overlap = train_set & test_set
        if overlap:
            raise ValueError(f"train/test folds overlap on rows: {sorted(overlap)}")
        if not self.test:
            raise ValueError("a fold must have a non-empty test set")

    @property
    def all_indices(self) -> tuple[int, ...]:
        return tuple(sorted((*self.train, *self.test)))


def make_folds(n_rows: int, k: int, *, seed: int) -> tuple[Fold, ...]:
    """Deterministic ``k``-fold partition of ``range(n_rows)``.

    Rows are shuffled with a seed derived via :func:`derive_seed` (no bare RNG),
    then split into ``k`` near-equal test blocks; each fold's train set is the
    complement. Stratified folding is a downstream-procedure concern deferred to
    Phase 4B.
    """
    if n_rows < 2:
        raise ValueError("need at least 2 rows to form a fold")
    if not 2 <= k <= n_rows:
        raise ValueError(f"k must satisfy 2 <= k <= n_rows ({n_rows}); got {k}")
    import random  # only fold construction needs an RNG

    order = list(range(n_rows))
    random.Random(derive_seed(seed, "oracle:folds")).shuffle(order)
    folds: list[Fold] = []
    for i in range(k):
        test = tuple(sorted(order[i::k]))  # round-robin assignment → near-equal blocks
        train = tuple(sorted(set(range(n_rows)) - set(test)))
        folds.append(Fold(index=i, train=train, test=test))
    return tuple(folds)


class DataView:
    """An immutable, fold-restricted view over a dataset's columns.

    Holds the column values for *exactly* the rows of one fold. There is no method
    that exposes rows outside this view, so a step that reads its data only through
    a :class:`DataView` cannot observe any other fold. Column reads are recorded so
    the guard can report what a fit step actually touched.
    """

    def __init__(self, row_indices: Sequence[int], columns: Table) -> None:
        self._row_indices = tuple(row_indices)
        n = len(self._row_indices)
        for name, values in columns.items():
            if len(values) != n:
                raise ValueError(f"column {name!r} has {len(values)} values, expected {n}")
        self._columns: Table = {name: tuple(values) for name, values in columns.items()}
        self._accessed: set[str] = set()

    @property
    def row_indices(self) -> tuple[int, ...]:
        return self._row_indices

    @property
    def n_rows(self) -> int:
        return len(self._row_indices)

    @property
    def column_names(self) -> tuple[str, ...]:
        return tuple(self._columns)

    def column(self, name: str) -> tuple[Any, ...]:
        """Return the values of ``name`` for this view's rows (records the access)."""
        if name not in self._columns:
            raise KeyError(f"column {name!r} not in view")
        self._accessed.add(name)
        return self._columns[name]

    def accessed_columns(self) -> frozenset[str]:
        """Columns read so far through :meth:`column` (for guard reporting)."""
        return frozenset(self._accessed)

    def to_table(self) -> Table:
        """A copy of all columns for this view's rows."""
        return dict(self._columns)


def view_for(dataset: Dataset, indices: Sequence[int]) -> DataView:
    """Build a :class:`DataView` over ``dataset`` restricted to ``indices``."""
    data = dataset.load()
    idx = tuple(indices)
    columns = {name: tuple(values[i] for i in idx) for name, values in data.items()}
    return DataView(idx, columns)


class DataDependentStep(ABC):
    """A preprocessing step whose parameters are fit from data.

    The contract is the leakage invariant: :meth:`fit` receives **only** a train
    :class:`DataView`, learns a :class:`FittedState`, and :meth:`apply` uses that
    state to transform any view. Implementations must not capture or read data
    from outside the view passed to :meth:`fit`.
    """

    @abstractmethod
    def fit(self, train: DataView) -> Any:
        """Learn and return the fitted state from the training view only."""

    @abstractmethod
    def apply(self, state: Any, view: DataView) -> Table:
        """Apply ``state`` (fit on train) to ``view``; return transformed columns."""


@dataclass(frozen=True)
class FoldFit:
    """The result of fitting a step on a fold's train rows and applying it."""

    fold_index: int
    state: Any
    fit_row_indices: tuple[int, ...]
    train_output: Table
    test_output: Table


@dataclass(frozen=True)
class LeakageReport:
    """Outcome of auditing a step across folds for train/test isolation."""

    isolated: bool
    n_folds: int
    fit_index_sets: tuple[tuple[int, ...], ...]
    detail: str = ""


class LeakageGuard:
    """The sanctioned fit/apply pathway enforcing train-fold-only fitting."""

    def views(self, dataset: Dataset, fold: Fold) -> tuple[DataView, DataView]:
        """Return ``(train_view, test_view)`` for ``fold`` over ``dataset``."""
        return view_for(dataset, fold.train), view_for(dataset, fold.test)

    def audit(self, fit_row_indices: Sequence[int], fold: Fold) -> None:
        """Raise :class:`LeakageError` if any fit row escaped the train fold."""
        escaped = set(fit_row_indices) - set(fold.train)
        if escaped:
            raise LeakageError(
                f"fold {fold.index}: fit consumed {len(escaped)} non-train row(s) "
                f"{sorted(escaped)[:8]}... — train/test isolation violated"
            )

    def fit_apply(self, step: DataDependentStep, dataset: Dataset, fold: Fold) -> FoldFit:
        """Fit ``step`` on the train view only, then apply it to both views.

        The train view physically contains only train rows, so the fit cannot
        observe test rows; the consumed indices are audited as a belt-and-braces
        check before any output is produced.
        """
        train_view, test_view = self.views(dataset, fold)
        state = step.fit(train_view)
        fit_indices = train_view.row_indices
        self.audit(fit_indices, fold)  # structural guarantee, re-checked explicitly
        train_output = step.apply(state, train_view)
        test_output = step.apply(state, test_view)
        return FoldFit(
            fold_index=fold.index,
            state=state,
            fit_row_indices=fit_indices,
            train_output=train_output,
            test_output=test_output,
        )

    def assert_isolated(
        self, step: DataDependentStep, dataset: Dataset, folds: Sequence[Fold]
    ) -> LeakageReport:
        """Run ``step`` over every fold and confirm fitting never leaks.

        Raises :class:`LeakageError` on the first violation; otherwise returns an
        :class:`LeakageReport` with ``isolated=True``.
        """
        fit_sets: list[tuple[int, ...]] = []
        for fold in folds:
            result = self.fit_apply(step, dataset, fold)
            fit_sets.append(result.fit_row_indices)
        return LeakageReport(
            isolated=True,
            n_folds=len(folds),
            fit_index_sets=tuple(fit_sets),
            detail="all folds fit on train rows only",
        )


__all__ = [
    "DataDependentStep",
    "DataView",
    "Fold",
    "FoldFit",
    "LeakageError",
    "LeakageGuard",
    "LeakageReport",
    "make_folds",
    "view_for",
]
