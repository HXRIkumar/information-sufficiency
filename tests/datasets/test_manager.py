"""Tests for the dataset manager (B1): metadata, validation, versioning, registry."""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import Arm
from aura_proto.datasets.manager import (
    ColumnSpec,
    Dataset,
    DatasetMetadata,
    DatasetRegistry,
    DatasetValidationError,
    InMemorySource,
)


def _metadata(dataset_id: str = "d1") -> DatasetMetadata:
    return DatasetMetadata(
        dataset_id=dataset_id,
        name=dataset_id,
        arm=Arm.SYNTHETIC,
        n_rows=3,
        domain="synthetic",
        target="y",
        columns=(
            ColumnSpec(name="x", dtype="float", semantic="a measurement"),
            ColumnSpec(name="c", dtype="str", logical_type="categorical"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )


def _dataset(dataset_id: str = "d1") -> Dataset:
    data = {"x": (1.0, 2.0, None), "c": ("a", "b", "a"), "y": (0, 1, 1)}
    return Dataset(_metadata(dataset_id), InMemorySource(data))


def test_valid_dataset_validates() -> None:
    _dataset().validate()  # should not raise


def test_unknown_dtype_rejected() -> None:
    with pytest.raises(ValueError, match="unknown dtype"):
        ColumnSpec(name="x", dtype="complex")


def test_target_must_be_a_column() -> None:
    with pytest.raises(ValueError, match="not a declared column"):
        DatasetMetadata(
            dataset_id="d",
            name="d",
            arm=Arm.SYNTHETIC,
            n_rows=1,
            columns=(ColumnSpec(name="x", dtype="int"),),
            target="missing",
        )


def test_validation_catches_length_mismatch() -> None:
    meta = _metadata()
    bad = Dataset(meta, InMemorySource({"x": (1.0, 2.0), "c": ("a", "b", "a"), "y": (0, 1, 1)}))
    with pytest.raises(DatasetValidationError, match="rows"):
        bad.validate()


def test_validation_catches_column_mismatch() -> None:
    meta = _metadata()
    bad = Dataset(meta, InMemorySource({"x": (1.0, 2.0, None), "y": (0, 1, 1)}))
    with pytest.raises(DatasetValidationError, match="column mismatch"):
        bad.validate()


def test_validation_catches_dtype_mismatch() -> None:
    meta = _metadata()
    bad = Dataset(
        meta, InMemorySource({"x": (1.0, "oops", None), "c": ("a", "b", "a"), "y": (0, 1, 1)})
    )
    with pytest.raises(DatasetValidationError, match="dtype"):
        bad.validate()


def test_bool_is_not_int() -> None:
    meta = DatasetMetadata(
        dataset_id="d",
        name="d",
        arm=Arm.SYNTHETIC,
        n_rows=2,
        columns=(ColumnSpec(name="n", dtype="int"),),
    )
    bad = Dataset(meta, InMemorySource({"n": (True, 1)}))
    with pytest.raises(DatasetValidationError):
        bad.validate()


def test_missing_counts() -> None:
    assert _dataset().missing_counts() == {"x": 1, "c": 0, "y": 0}


def test_content_hash_is_deterministic_and_content_addressed() -> None:
    assert _dataset().content_hash == _dataset().content_hash
    # Same content, different id -> same content version.
    assert _dataset("d1").content_hash == _dataset("d2").content_hash


def test_content_hash_changes_with_data() -> None:
    other = Dataset(
        _metadata(), InMemorySource({"x": (1.0, 2.0, 9.0), "c": ("a", "b", "a"), "y": (0, 1, 1)})
    )
    assert other.content_hash != _dataset().content_hash


def test_load_returns_independent_copy() -> None:
    ds = _dataset()
    loaded = ds.load()
    loaded["x"] = (99.0,)
    assert ds.load()["x"] == (1.0, 2.0, None)


def test_registry_register_get_list_version() -> None:
    reg = DatasetRegistry()
    ds = _dataset()
    version = reg.register(ds)
    assert version == ds.content_hash
    assert reg.get("d1") is ds
    assert reg.list() == ["d1"]
    assert reg.version_of("d1") == ds.content_hash
    assert "d1" in reg and len(reg) == 1


def test_registry_reregister_same_content_is_idempotent() -> None:
    reg = DatasetRegistry()
    reg.register(_dataset())
    reg.register(_dataset())  # identical content -> fine
    assert len(reg) == 1


def test_registry_rejects_conflicting_version() -> None:
    reg = DatasetRegistry()
    reg.register(_dataset())
    conflicting = Dataset(
        _metadata(), InMemorySource({"x": (5.0, 6.0, 7.0), "c": ("a", "b", "a"), "y": (0, 1, 1)})
    )
    with pytest.raises(DatasetValidationError, match="different version"):
        reg.register(conflicting)
