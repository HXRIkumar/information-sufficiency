"""Reference pipeline + fold assembly (Oracle Design v1 sec.1/sec.5, Roadmap E-1) — Phase 4B.

Builds the downstream feature matrix for one fold while holding everything except
the studied decision constant (the reference pipeline ``P_ref``). The studied
feature gets the candidate decision; every other (non-target) column gets a fixed,
leakage-safe reference encoding. **All** data-dependent fitting happens on the
train view only — obtained through the Phase 4A :class:`LeakageGuard`, so the
train/test isolation invariant holds for the whole matrix, not just the studied
column.

Returns numeric ``(X_train, y_train, X_test, y_test)`` arrays; row masks from
``drop_rows``/``remove_rows`` and zero-column outputs from ``drop`` decisions are
honoured here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from aura_proto.common.schemas import DecisionType
from aura_proto.oracle.leakage import LeakageGuard
from aura_proto.oracle.transforms import (
    DecisionTransform,
    OneHotEncode,
    Standardize,
    build_transform,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.datasets.manager import ColumnSpec, Dataset
    from aura_proto.oracle.leakage import DataView, Fold


class PipelineError(RuntimeError):
    """Raised when a fold cannot be assembled (e.g. an empty feature matrix)."""


@dataclass(frozen=True)
class FoldMatrices:
    """Assembled, leakage-safe arrays for one fold."""

    x_train: np.ndarray
    y_train: np.ndarray
    x_test: np.ndarray
    y_test: np.ndarray


def _is_numeric_ref(spec: ColumnSpec) -> bool:
    """Whether a *non-studied* column is treated as numeric by the reference pipeline.

    The oracle is truth-side and may use ``logical_type`` to encode context columns.
    """
    return spec.dtype in ("int", "float") and spec.logical_type != "categorical"


def _reference_transform(spec: ColumnSpec) -> DecisionTransform:
    """Fixed reference encoding for a non-studied column."""
    return Standardize() if _is_numeric_ref(spec) else OneHotEncode()


def _fit_apply(
    transform: DecisionTransform,
    feature: str,
    train_view: DataView,
    test_view: DataView,
    *,
    target: str | None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None]:
    state = transform.fit(train_view, feature, target=target)
    train_block = transform.apply(state, train_view, feature)
    test_block = transform.apply(state, test_view, feature)
    train_mask = transform.row_mask(state, train_view, feature)
    test_mask = transform.row_mask(state, test_view, feature)
    return train_block, test_block, train_mask, test_mask


def assemble_fold(
    dataset: Dataset,
    fold: Fold,
    *,
    decision_type: DecisionType,
    feature: str,
    candidate_label: str,
    guard: LeakageGuard | None = None,
) -> FoldMatrices:
    """Assemble the downstream matrices for one candidate on one fold.

    Raises:
        PipelineError: if the dataset has no target, or the matrix is empty.
    """
    target = dataset.metadata.target
    if target is None:
        raise PipelineError("downstream scoring requires a target column")
    guard = guard or LeakageGuard()
    train_view, test_view = guard.views(dataset, fold)
    # Structural re-check: the views expose only their fold's rows.
    guard.audit(train_view.row_indices, fold)

    studied = build_transform(decision_type, candidate_label)
    blocks_train: list[np.ndarray] = []
    blocks_test: list[np.ndarray] = []
    keep_train = np.ones(train_view.n_rows, dtype=bool)
    keep_test = np.ones(test_view.n_rows, dtype=bool)

    s_tr, s_te, m_tr, m_te = _fit_apply(studied, feature, train_view, test_view, target=target)
    blocks_train.append(s_tr)
    blocks_test.append(s_te)
    if m_tr is not None:
        keep_train &= m_tr
    if m_te is not None:
        keep_test &= m_te

    for spec in dataset.metadata.columns:
        if spec.name in (feature, target):
            continue
        ref = _reference_transform(spec)
        r_tr, r_te, _, _ = _fit_apply(ref, spec.name, train_view, test_view, target=target)
        blocks_train.append(r_tr)
        blocks_test.append(r_te)

    x_train = np.hstack(blocks_train) if blocks_train else np.empty((train_view.n_rows, 0))
    x_test = np.hstack(blocks_test) if blocks_test else np.empty((test_view.n_rows, 0))
    if x_train.shape[1] == 0:
        raise PipelineError(f"empty feature matrix for {decision_type.value}/{candidate_label}")

    y_train = np.array(
        [train_view.column(target)[i] for i in range(train_view.n_rows)], dtype=float
    )
    y_test = np.array([test_view.column(target)[i] for i in range(test_view.n_rows)], dtype=float)

    return FoldMatrices(
        x_train=x_train[keep_train],
        y_train=y_train[keep_train],
        x_test=x_test[keep_test],
        y_test=y_test[keep_test],
    )


__all__ = ["FoldMatrices", "PipelineError", "assemble_fold"]
