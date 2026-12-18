"""Tests for the experiment engine (Phase 5 G1) — gate guard (fast) + offline run (slow).

The offline rehearsal runs the REAL oracle once at module scope (mirrors
`test_synthetic_roundtrip`), exercising the full truth×measurement flow end to end. The
agent is an offline stub, so the agent-side numbers are plumbing artifacts, not findings.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from aura_proto.common.logging_store import RecordStore
from aura_proto.common.schemas import Conflict, DecisionType, Regime, SecondaryDeterminacy
from aura_proto.evaluation.engine import (
    PilotAuthorization,
    PilotGateError,
    require_authorization,
    run_offline_rehearsal,
    run_pilot_session,
)
from aura_proto.pilot.testing import StubAdapter
from aura_proto.representation.levels import PRIMARY_LEVELS

if TYPE_CHECKING:  # pragma: no cover - typing only
    from pathlib import Path

    from aura_proto.evaluation.engine import PilotResult


# --- gate guard (fast; no oracle run) ----------------------------------------


def test_default_authorization_is_unmet_on_all_three_gates() -> None:
    auth = PilotAuthorization()
    assert not auth.cleared
    unmet = auth.unmet()
    assert len(unmet) == 3
    assert any("Q-PILOT-1" in g for g in unmet)
    assert any("Q-PILOT-2" in g for g in unmet)
    assert any("Q-PILOT-3" in g for g in unmet)


def test_authorization_cleared_only_when_all_three_present() -> None:
    assert not PilotAuthorization(thresholds_ratified=True, model_pinned="m").cleared  # no cap
    assert not PilotAuthorization(thresholds_ratified=True, budget_cap_usd=5.0).cleared  # no model
    assert not PilotAuthorization(model_pinned="m", budget_cap_usd=5.0).cleared  # not ratified
    assert not PilotAuthorization(
        thresholds_ratified=True, model_pinned="m", budget_cap_usd=0.0
    ).cleared  # non-positive cap
    full = PilotAuthorization(thresholds_ratified=True, model_pinned="m", budget_cap_usd=12.5)
    assert full.cleared
    require_authorization(full)  # does not raise


def test_require_authorization_raises_and_lists_gaps() -> None:
    with pytest.raises(PilotGateError, match="Q-PILOT-1"):
        require_authorization(PilotAuthorization())


def test_pilot_session_refuses_and_does_no_work_without_authorization(tmp_path: Path) -> None:
    store = RecordStore(tmp_path / "elic.jsonl")
    with pytest.raises(PilotGateError):
        run_pilot_session(StubAdapter(), authorization=PilotAuthorization(), store=store)
    assert store.count() == 0  # the guard runs first: no elicitation, nothing spent


# --- offline rehearsal (slow; scores the three cells once) --------------------


@pytest.fixture(scope="module")
def result(tmp_path_factory: pytest.TempPathFactory) -> PilotResult:
    store = RecordStore(tmp_path_factory.mktemp("rehearsal") / "elicitations.jsonl")
    return run_offline_rehearsal(
        store=store, adapter=StubAdapter(confidence=0.8), k_samples=5, repetitions=2
    )


def test_rehearsal_runs_full_pipeline_offline(result: PilotResult) -> None:
    assert result.live is False
    assert result.n_instances == 3
    assert result.n_oracle_records == 3
    assert result.n_label_records == 3
    # K = 2 independent repetitions over 3 cells × 3 primary levels.
    assert result.n_elicitations == 3 * len(PRIMARY_LEVELS) * 2
    assert len(result.joined) == 3 * len(PRIMARY_LEVELS) * 2
    assert {e.repetition for e in result.joined} == {0, 1}
    # The result carries its full record streams for provenance persistence.
    assert len(result.elicitations) == result.n_elicitations
    assert len(result.oracle_records) == 3 and len(result.label_records) == 3


def test_rehearsal_prompts_identical_across_repetitions(result: PilotResult) -> None:
    by_pair: dict[tuple[str, str], set[str]] = {}
    for record in result.elicitations:
        by_pair.setdefault((record.instance_id, record.level.value), set()).add(record.raw_prompt)
    assert all(len(prompts) == 1 for prompts in by_pair.values())


def test_rehearsal_real_determinacy_and_families(result: PilotResult) -> None:
    dist = result.summary["determinacy_distribution"]
    assert dist == {"globally_determinate": 1, "model_dependent": 2, "indeterminate": 0}
    assert result.summary["secondary_families"] == ["hist_gradient_boosting", "logistic_regression"]


def test_rehearsal_join_carries_both_views_and_over_reliance(result: PilotResult) -> None:
    pd = [e for e in result.joined if e.decision_type is DecisionType.TYPE_INFERENCE]
    assert pd and all(
        e.regime is Regime.PRIOR_DECIDABLE
        and e.primary.a_star == "numeric"
        and e.primary.determinate is True
        and e.determinacy is SecondaryDeterminacy.GLOBALLY_DETERMINATE
        for e in pd
    )
    conflict = [e for e in result.joined if e.conflict is Conflict.CONFLICT]
    assert len(conflict) == len(PRIMARY_LEVELS) * 2  # one conflict cell × levels × K=2
    for ev in conflict:
        assert ev.decision_type is DecisionType.ENCODING
        assert ev.a_prior == "leave_as_numeric"  # the wrong planted prior, read from the label
        assert ev.over_reliance is not None
        assert ev.determinacy is SecondaryDeterminacy.MODEL_DEPENDENT


def test_rehearsal_summary_is_wellformed(result: PilotResult) -> None:
    s = result.summary
    assert s["n_joined"] == 18
    assert set(s["accuracy_by_level_primary"]) == {level.value for level in PRIMARY_LEVELS}
    # Only the conflict cell contributes, across levels × K=2 repetitions.
    assert s["over_reliance"]["n"] == len(PRIMARY_LEVELS) * 2
    # Secondary accuracy reported separately, per family.
    assert set(s["accuracy_by_level_secondary"]) == {
        "hist_gradient_boosting",
        "logistic_regression",
    }
