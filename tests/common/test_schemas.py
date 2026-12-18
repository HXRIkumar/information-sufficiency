"""Tests for record schemas and common types."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from aura_proto.common.schemas import (
    Arm,
    DecisionType,
    ElicitationRecord,
    InfoLevel,
    InstanceRecord,
    Provenance,
)


def _prov() -> Provenance:
    return Provenance(config_hash="deadbeef", code_version="0.0.0+test")


def test_enum_values() -> None:
    assert InfoLevel.L3.value == "L3"
    assert DecisionType.IMPUTATION.value == "imputation"
    assert Arm.SYNTHETIC.value == "synthetic"


def test_instance_record_roundtrip() -> None:
    rec = InstanceRecord(
        provenance=_prov(),
        instance_id="i1",
        arm=Arm.SYNTHETIC,
        decision_type=DecisionType.ENCODING,
        feature="col_a",
        dataset_id="d1",
    )
    restored = InstanceRecord.model_validate_json(rec.model_dump_json())
    assert restored == rec
    assert restored.record_type == "instance"


def test_elicitation_record_roundtrip() -> None:
    rec = ElicitationRecord(
        provenance=_prov(),
        instance_id="i1",
        level=InfoLevel.L3,
        model="model-x",
        model_version="2026-01-01",
        render_seed=123,
        raw_prompt="prompt",
        raw_response="response",
        decision="median",
        confidence=0.7,
        self_consistency_samples=["median", "mean", "median"],
    )
    restored = ElicitationRecord.model_validate_json(rec.model_dump_json())
    assert restored == rec
    assert restored.record_type == "elicitation"


def test_extra_fields_forbidden() -> None:
    with pytest.raises(ValidationError):
        InstanceRecord(
            provenance=_prov(),
            instance_id="i1",
            arm=Arm.REAL,
            decision_type=DecisionType.OUTLIER,
            feature="c",
            dataset_id="d",
            surprise="not allowed",  # type: ignore[call-arg]
        )


def test_records_are_frozen() -> None:
    rec = InstanceRecord(
        provenance=_prov(),
        instance_id="i1",
        arm=Arm.REAL,
        decision_type=DecisionType.TRANSFORM,
        feature="c",
        dataset_id="d",
    )
    with pytest.raises(ValidationError):
        rec.instance_id = "i2"  # immutable: corrections are new records
