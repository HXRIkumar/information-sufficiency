"""Tests for the planted-truth schemas (PlantedTruth, PlantedTruthRecord)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from aura_proto.common.schemas import (
    Conflict,
    DecisionType,
    PlantedTruth,
    PlantedTruthRecord,
    Provenance,
    Regime,
)


def _prov() -> Provenance:
    return Provenance(config_hash="deadbeef", code_version="0.0.0+test")


def test_reachable_cells_construct() -> None:
    pd_agree = PlantedTruth(
        regime=Regime.PRIOR_DECIDABLE, conflict=Conflict.AGREE, known_correct="numeric"
    )
    dc_agree = PlantedTruth(
        regime=Regime.DATA_CONTINGENT, conflict=Conflict.AGREE, known_correct="log"
    )
    dc_conflict = PlantedTruth(
        regime=Regime.DATA_CONTINGENT, conflict=Conflict.CONFLICT, known_correct="one_hot"
    )
    assert {pd_agree.regime, dc_agree.regime, dc_conflict.regime} == {
        Regime.PRIOR_DECIDABLE,
        Regime.DATA_CONTINGENT,
    }


def test_conflict_implies_dc() -> None:
    # conflict ⟹ DC: a conflict planted as PD is rejected.
    with pytest.raises(ValidationError, match="conflict requires regime DC"):
        PlantedTruth(regime=Regime.PRIOR_DECIDABLE, conflict=Conflict.CONFLICT, known_correct="x")


def test_pd_implies_agree() -> None:
    # PD ⟹ agree is enforced via the conflict-implies-DC identity (PD+conflict rejected).
    with pytest.raises(ValidationError):
        PlantedTruth(regime=Regime.PRIOR_DECIDABLE, conflict=Conflict.CONFLICT, known_correct="x")


def test_planted_truth_is_frozen_and_forbids_extra() -> None:
    truth = PlantedTruth(
        regime=Regime.DATA_CONTINGENT, conflict=Conflict.AGREE, known_correct="log"
    )
    with pytest.raises(ValidationError):
        truth.known_correct = "median"  # frozen
    with pytest.raises(ValidationError):
        PlantedTruth(
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.AGREE,
            known_correct="log",
            extra="nope",  # type: ignore[call-arg]
        )


def test_a_prior_defaults_to_none() -> None:
    truth = PlantedTruth(
        regime=Regime.PRIOR_DECIDABLE, conflict=Conflict.AGREE, known_correct="numeric"
    )
    assert truth.a_prior is None  # additive, optional


def test_a_prior_agree_must_equal_known_correct() -> None:
    # agree ⟹ a_prior == known_correct
    ok = PlantedTruth(
        regime=Regime.DATA_CONTINGENT, conflict=Conflict.AGREE, known_correct="log", a_prior="log"
    )
    assert ok.a_prior == "log"
    with pytest.raises(ValidationError, match="agree requires a_prior == known_correct"):
        PlantedTruth(
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.AGREE,
            known_correct="log",
            a_prior="none",
        )


def test_a_prior_conflict_must_differ_from_known_correct() -> None:
    # conflict ⟹ a_prior != known_correct
    ok = PlantedTruth(
        regime=Regime.DATA_CONTINGENT,
        conflict=Conflict.CONFLICT,
        known_correct="one_hot",
        a_prior="leave_as_numeric",
    )
    assert ok.a_prior == "leave_as_numeric"
    with pytest.raises(ValidationError, match="conflict requires a_prior != known_correct"):
        PlantedTruth(
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.CONFLICT,
            known_correct="one_hot",
            a_prior="one_hot",
        )


def test_planted_truth_record_roundtrip() -> None:
    rec = PlantedTruthRecord(
        provenance=_prov(),
        instance_id="i1",
        dataset_id="d1",
        feature="region_code",
        decision_type=DecisionType.ENCODING,
        planted=PlantedTruth(
            regime=Regime.DATA_CONTINGENT, conflict=Conflict.CONFLICT, known_correct="one_hot"
        ),
    )
    restored = PlantedTruthRecord.model_validate_json(rec.model_dump_json())
    assert restored == rec
    assert restored.record_type == "planted_truth"
    assert restored.planted.known_correct == "one_hot"
