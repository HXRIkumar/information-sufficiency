"""Tests for semantics-preserving perturbations (B2) and the structural check."""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import Arm
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.datasets.perturb import (
    Compose,
    MonotonicValueTransform,
    PerturbationResult,
    RelabelCategories,
    RenameColumns,
    semantics_preserved,
)


def _dataset() -> Dataset:
    meta = DatasetMetadata(
        dataset_id="d1",
        name="d1",
        arm=Arm.SYNTHETIC,
        n_rows=4,
        target="y",
        columns=(
            ColumnSpec(name="num", dtype="float", semantic="a measurement"),
            ColumnSpec(name="cat", dtype="str", logical_type="categorical"),
            ColumnSpec(name="code", dtype="int", logical_type="categorical"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )
    data = {
        "num": (1.0, 2.0, None, 4.0),
        "cat": ("a", "b", "a", "c"),
        "code": (0, 1, 0, 2),
        "y": (0, 1, 1, 0),
    }
    return Dataset(meta, InMemorySource(data))


def test_rename_preserves_semantics_and_maps_columns() -> None:
    ds = _dataset()
    result = RenameColumns({"num": "x_renamed", "y": "target_renamed"}).apply(ds)
    assert result.column_map["num"] == "x_renamed"
    assert result.column_map["cat"] == "cat"  # unmapped columns map to themselves
    assert result.dataset.metadata.target == "target_renamed"
    check = semantics_preserved(ds, result)
    assert check.preserved, check.reasons


def test_rename_rejects_non_injective_mapping() -> None:
    with pytest.raises(ValueError, match="injective"):
        RenameColumns({"num": "z", "cat": "z"})


def test_monotonic_value_transform_preserves_rank_order() -> None:
    ds = _dataset()
    result = MonotonicValueTransform({"num": (3.0, 10.0)}).apply(ds)
    # Missingness preserved; values rescaled monotonically.
    assert result.dataset.load()["num"] == (13.0, 16.0, None, 22.0)
    assert semantics_preserved(ds, result).preserved


def test_monotonic_rejects_non_positive_scale() -> None:
    with pytest.raises(ValueError, match="positive"):
        MonotonicValueTransform({"num": (-1.0, 0.0)})


def test_monotonic_rejects_non_numeric_column() -> None:
    ds = _dataset()
    with pytest.raises(ValueError, match="numeric"):
        MonotonicValueTransform({"cat": (2.0, 0.0)}).apply(ds)


def test_relabel_categories_preserves_grouping() -> None:
    ds = _dataset()
    result = RelabelCategories({"cat": {"a": "Z", "b": "Y", "c": "X"}}).apply(ds)
    assert result.dataset.load()["cat"] == ("Z", "Y", "Z", "X")
    assert semantics_preserved(ds, result).preserved


def test_relabel_rejects_non_bijective_mapping() -> None:
    with pytest.raises(ValueError, match="bijective"):
        RelabelCategories({"cat": {"a": "Z", "b": "Z"}})


def test_compose_chains_and_composes_column_map() -> None:
    ds = _dataset()
    perturbation = Compose(
        [
            RenameColumns({"num": "measurement"}),
            MonotonicValueTransform({"measurement": (2.0, 1.0)}),
            RelabelCategories({"cat": {"a": "A", "b": "B", "c": "C"}}),
        ]
    )
    result = perturbation.apply(ds)
    assert result.column_map["num"] == "measurement"
    assert result.dataset.load()["measurement"] == (3.0, 5.0, None, 9.0)
    assert semantics_preserved(ds, result).preserved


def test_check_flags_changed_grouping() -> None:
    # A hand-built result that collapses two categories breaks the grouping partition.
    ds = _dataset()
    meta = ds.metadata
    broken_data = {**ds.load(), "cat": ("a", "a", "a", "c")}
    broken = Dataset(meta.model_copy(update={"dataset_id": "broken"}), InMemorySource(broken_data))
    result = PerturbationResult(broken, {name: name for name in meta.column_names})
    check = semantics_preserved(ds, result)
    assert not check.preserved
    assert any("grouping" in r for r in check.reasons)


def test_check_flags_changed_rank_order() -> None:
    ds = _dataset()
    meta = ds.metadata
    # Reversing magnitudes breaks numeric rank-order.
    broken_data = {**ds.load(), "num": (4.0, 2.0, None, 1.0)}
    broken = Dataset(meta.model_copy(update={"dataset_id": "broken"}), InMemorySource(broken_data))
    result = PerturbationResult(broken, {name: name for name in meta.column_names})
    check = semantics_preserved(ds, result)
    assert not check.preserved
    assert any("rank-order" in r for r in check.reasons)


def test_check_flags_changed_missingness() -> None:
    ds = _dataset()
    meta = ds.metadata
    broken_data = {**ds.load(), "num": (1.0, 2.0, 3.0, 4.0)}  # filled the missing cell
    broken = Dataset(meta.model_copy(update={"dataset_id": "broken"}), InMemorySource(broken_data))
    result = PerturbationResult(broken, {name: name for name in meta.column_names})
    check = semantics_preserved(ds, result)
    assert not check.preserved
    assert any("missingness" in r for r in check.reasons)
