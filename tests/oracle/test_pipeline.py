"""Tests for the reference-pipeline fold assembler (E-1): assembly + leakage."""

from __future__ import annotations

import numpy as np
import pytest

from aura_proto.common.schemas import Arm, DecisionType
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.oracle.leakage import Fold
from aura_proto.oracle.pipeline import PipelineError, assemble_fold


def _dataset(x_values: tuple) -> Dataset:
    meta = DatasetMetadata(
        dataset_id="d",
        name="d",
        arm=Arm.SYNTHETIC,
        n_rows=6,
        target="y",
        columns=(
            ColumnSpec(name="x", dtype="float"),
            ColumnSpec(name="g", dtype="str", logical_type="categorical"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )
    data = {"x": x_values, "g": ("A", "B", "A", "B", "A", "B"), "y": (0, 1, 0, 1, 0, 1)}
    return Dataset(meta, InMemorySource(data))


_FOLD = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))


def test_assemble_shapes() -> None:
    ds = _dataset((1.0, 2.0, 3.0, 4.0, 5.0, 6.0))
    m = assemble_fold(
        ds, _FOLD, decision_type=DecisionType.TRANSFORM, feature="x", candidate_label="standardize"
    )
    assert m.x_train.shape[0] == 4 and m.x_test.shape[0] == 2
    assert m.y_train.shape == (4,) and m.y_test.shape == (2,)
    # studied feature (1 col) + reference one-hot of g (2 cols) = 3 columns.
    assert m.x_train.shape[1] == m.x_test.shape[1] == 3


def test_assembly_is_leakage_safe_against_test_perturbation() -> None:
    # Perturbing TEST-fold values must not change the TRAIN matrix (fit on train only).
    base = _dataset((1.0, 2.0, 3.0, 4.0, 5.0, 6.0))
    perturbed = _dataset((1.0, 2.0, 3.0, 4.0, 999.0, -999.0))  # only test rows 4,5 changed
    a = assemble_fold(
        base,
        _FOLD,
        decision_type=DecisionType.TRANSFORM,
        feature="x",
        candidate_label="standardize",
    )
    b = assemble_fold(
        perturbed,
        _FOLD,
        decision_type=DecisionType.TRANSFORM,
        feature="x",
        candidate_label="standardize",
    )
    assert np.allclose(a.x_train, b.x_train)  # train matrix unchanged → no leakage


def test_drop_column_removes_studied_feature() -> None:
    ds = _dataset((1.0, 2.0, 3.0, 4.0, 5.0, 6.0))
    m = assemble_fold(
        ds, _FOLD, decision_type=DecisionType.IMPUTATION, feature="x", candidate_label="drop_column"
    )
    # Only the reference one-hot of g remains (2 cols).
    assert m.x_train.shape[1] == 2


def test_empty_matrix_raises() -> None:
    meta = DatasetMetadata(
        dataset_id="s",
        name="s",
        arm=Arm.SYNTHETIC,
        n_rows=4,
        target="y",
        columns=(ColumnSpec(name="x", dtype="float"), ColumnSpec(name="y", dtype="int")),
    )
    ds = Dataset(meta, InMemorySource({"x": (1.0, 2.0, 3.0, 4.0), "y": (0, 1, 0, 1)}))
    fold = Fold(index=0, train=(0, 1), test=(2, 3))
    with pytest.raises(PipelineError, match="empty feature matrix"):
        assemble_fold(
            ds,
            fold,
            decision_type=DecisionType.IMPUTATION,
            feature="x",
            candidate_label="drop_column",
        )


def test_missing_target_raises() -> None:
    meta = DatasetMetadata(
        dataset_id="n",
        name="n",
        arm=Arm.SYNTHETIC,
        n_rows=4,
        columns=(ColumnSpec(name="x", dtype="float"),),
    )
    ds = Dataset(meta, InMemorySource({"x": (1.0, 2.0, 3.0, 4.0)}))
    fold = Fold(index=0, train=(0, 1), test=(2, 3))
    with pytest.raises(PipelineError, match="target"):
        assemble_fold(
            ds, fold, decision_type=DecisionType.TRANSFORM, feature="x", candidate_label="none"
        )
