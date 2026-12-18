"""Offline tests for the confirmatory sizing/cost estimator (zero API calls)."""

from __future__ import annotations

from aura_proto.evaluation.confirmatory_plan import (
    PILOT_TOKENS_PER_CHAR,
    build_confirmatory_plan,
)
from aura_proto.representation.levels import PRIMARY_LEVELS


def test_plan_counts_follow_the_proposed_envelope() -> None:
    plan = build_confirmatory_plan(replicates_per_family=24, repetitions=2, k_samples=10)
    assert len(plan["families"]) == 6
    assert plan["instances"] == 6 * 24
    pairs = plan["instances"] * len(PRIMARY_LEVELS)
    assert plan["planned_api_calls"]["decision"] == pairs * 2
    assert plan["planned_api_calls"]["sampling"] == pairs * 2
    assert plan["planned_completions_returned"] == pairs * 2 * (1 + 10)
    assert plan["estimated_tokens"]["input_tokens"] > 0
    assert plan["estimated_cost_usd"] > 0


def test_plan_uses_measured_pilot_calibration_and_fits_proposed_cap() -> None:
    assert 0.5 < PILOT_TOKENS_PER_CHAR < 0.6  # measured 26,235 tokens / 47,032 chars
    plan = build_confirmatory_plan()
    assert plan["estimate_within_proposed_cap"] is True
    assert plan["estimated_cost_usd"] < plan["proposed_hard_cap_usd"]


def test_plan_is_deterministic() -> None:
    a = build_confirmatory_plan(replicates_per_family=5)
    b = build_confirmatory_plan(replicates_per_family=5)
    assert a == b
