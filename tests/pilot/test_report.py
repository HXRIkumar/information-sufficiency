"""Tests for the E4 metrics serializer `summarize` (Phase 5B, offline, fast)."""

from __future__ import annotations

import json

from aura_proto.common.schemas import InfoLevel
from aura_proto.pilot.join import join_evaluations
from aura_proto.pilot.report import summarize

from .conftest import (
    DC_AGREE,
    DC_CONFLICT,
    PD_AGREE,
    PRIMARY_FAMILY,
    SECONDARY_FAMILY,
)


def _joined(cells, make_elicitation):
    elicitations = [
        make_elicitation(
            PD_AGREE, InfoLevel.L0, "numeric", confidence=0.9, samples=("numeric", "numeric")
        ),
        make_elicitation(DC_AGREE, InfoLevel.L0, "log", confidence=0.5, samples=("log", "log")),
        make_elicitation(
            DC_CONFLICT,
            InfoLevel.L0,
            "leave_as_numeric",
            confidence=0.6,
            samples=("one_hot", "ordinal"),
        ),
    ]
    return join_evaluations(elicitations, cells.oracle, cells.labels)


def test_summarize_is_json_serializable_and_wellformed(cells, make_elicitation) -> None:
    summary = summarize(_joined(cells, make_elicitation))
    # Round-trips through JSON (all keys/values are plain types).
    assert json.loads(json.dumps(summary)) == summary
    assert summary["n_joined"] == 3
    assert summary["secondary_families"] == [PRIMARY_FAMILY, SECONDARY_FAMILY]
    assert set(summary["accuracy_by_level_secondary"]) == {PRIMARY_FAMILY, SECONDARY_FAMILY}


def test_summarize_reports_determinacy_and_over_reliance(cells, make_elicitation) -> None:
    summary = summarize(_joined(cells, make_elicitation))
    assert summary["determinacy_distribution"] == {
        "globally_determinate": 1,
        "model_dependent": 2,
        "indeterminate": 0,
    }
    # The one conflict cell chose the wrong prior → over-reliance 1/1.
    assert summary["over_reliance"] == {"n": 1, "n_over": 1, "rate": 1.0}
