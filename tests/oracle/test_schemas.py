"""Tests for the oracle data structures (common/schemas.py oracle records)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from aura_proto.common.schemas import (
    Arm,
    CandidateScore,
    DecisionType,
    IndeterminacyReason,
    OracleRecord,
    Provenance,
    RegimeSensitivityEntry,
)


def _prov() -> Provenance:
    return Provenance(config_hash="oracle", code_version="4a")


def test_indeterminacy_reason_values() -> None:
    assert IndeterminacyReason.INSUFFICIENT_A_T.value == "insufficient_A_t"
    assert IndeterminacyReason.NONE.value == "none"
    assert {r.value for r in IndeterminacyReason} == {
        "none",
        "all_acceptable",
        "insufficient_A_t",
        "high_variance",
        "oracle_failure",
    }


def test_candidate_score_defaults_are_empty() -> None:
    cs = CandidateScore(label="median")
    assert cs.q_hat is None and cs.q_var is None
    assert cs.per_seed_scores == () and cs.per_family_scores == ()


def test_oracle_record_skeleton_roundtrip() -> None:
    rec = OracleRecord(
        provenance=_prov(),
        instance_id="i1",
        dataset_hash="abc123",
        decision_type=DecisionType.ENCODING,
        feature="region_code",
        arm=Arm.SYNTHETIC,
        candidates=(CandidateScore(label="one_hot"), CandidateScore(label="ordinal")),
        indeterminacy_reason=IndeterminacyReason.NONE,
    )
    restored = OracleRecord.model_validate_json(rec.model_dump_json())
    assert restored == rec
    assert restored.record_type == "oracle"
    assert restored.a_star is None and restored.determinate is None


def test_oracle_record_is_frozen_and_forbids_extra() -> None:
    rec = OracleRecord(
        provenance=_prov(),
        instance_id="i1",
        dataset_hash="h",
        decision_type=DecisionType.TRANSFORM,
        feature="x",
        arm=Arm.SYNTHETIC,
    )
    with pytest.raises(ValidationError):
        rec.a_star = "log"  # frozen
    with pytest.raises(ValidationError):
        OracleRecord(
            provenance=_prov(),
            instance_id="i1",
            dataset_hash="h",
            decision_type=DecisionType.TRANSFORM,
            feature="x",
            arm=Arm.SYNTHETIC,
            surprise="no",  # type: ignore[call-arg]
        )


def test_regime_sensitivity_entry() -> None:
    entry = RegimeSensitivityEntry(perturbation_id="p1", a_star_pi="median", changed=True)
    assert entry.changed is True
    assert RegimeSensitivityEntry(perturbation_id="p2").changed is False
