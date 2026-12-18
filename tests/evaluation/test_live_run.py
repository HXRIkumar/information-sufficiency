"""Offline tests for the authorized live-run helpers (no API call anywhere)."""

from __future__ import annotations

from pathlib import Path

from aura_proto.common.logging_store import RecordStore
from aura_proto.common.schemas import InfoLevel
from aura_proto.evaluation.live_run import (
    HARD_CAP_USD,
    K_SAMPLES,
    REPETITIONS,
    build_plan,
    offline_replay_matches,
    parse_rates,
    prompts_reproducible,
)
from aura_proto.pilot.runner import run_pilot
from aura_proto.pilot.testing import StubAdapter
from aura_proto.representation.levels import PRIMARY_LEVELS


def test_build_plan_counts_from_actual_implementation() -> None:
    plan = build_plan()
    pairs = plan["instance_level_pairs"]
    assert plan["instances"] == 3  # the implemented pipeline's three planted cells
    assert plan["levels"] == [level.value for level in PRIMARY_LEVELS]
    assert pairs == 3 * len(PRIMARY_LEVELS)
    assert plan["planned_api_calls"]["decision"] == pairs * REPETITIONS
    assert plan["planned_api_calls"]["sampling"] == pairs * REPETITIONS
    assert plan["planned_completions_returned"] == pairs * REPETITIONS * (1 + K_SAMPLES)
    assert plan["estimated_tokens"]["input_tokens"] > 0
    assert 0 < plan["estimated_cost_usd"] < HARD_CAP_USD  # sanity: far inside the cap
    assert plan["estimate_within_cap"] is True


def test_build_plan_is_deterministic_offline() -> None:
    a, b = build_plan(), build_plan()
    assert a["prompts"] == b["prompts"]
    assert a["estimated_cost_usd"] == b["estimated_cost_usd"]


def _two_repetitions(tmp_path: Path):
    store = RecordStore(tmp_path / "elic.jsonl")
    records = []
    for repetition in range(2):
        records.extend(run_pilot(StubAdapter(), store=store, k_samples=2, repetition=repetition))
    return records


def test_parse_rates_counts_decisions_and_samples(tmp_path: Path) -> None:
    records = _two_repetitions(tmp_path)
    rates = parse_rates(records)
    assert rates["decision_outputs"] == 18  # 3 cells × 3 levels × 2 repetitions
    assert rates["sample_outputs"] == 36  # k=2 per record
    assert rates["parse_rate"] == 1.0  # the stub always emits an admissible label


def test_prompts_reproducible_across_repetitions(tmp_path: Path) -> None:
    records = _two_repetitions(tmp_path)
    assert prompts_reproducible(records) is True
    # Corrupt one prompt → the check must fail.
    broken = [records[0].model_copy(update={"raw_prompt": "TAMPERED"}), *records[1:]]
    assert prompts_reproducible(broken) is False


def test_offline_replay_matches_stub_run(tmp_path: Path) -> None:
    records = _two_repetitions(tmp_path)
    assert offline_replay_matches(records) is True


def test_offline_replay_detects_divergence(tmp_path: Path) -> None:
    records = _two_repetitions(tmp_path)
    tampered = [r.model_copy(update={"raw_prompt": r.raw_prompt + "X"}) for r in records]
    assert offline_replay_matches(tampered) is False


def test_run_pilot_stamps_repetition(tmp_path: Path) -> None:
    store = RecordStore(tmp_path / "elic.jsonl")
    rep1 = run_pilot(StubAdapter(), store=store, levels=(InfoLevel.L2,), repetition=1)
    assert all(record.repetition == 1 for record in rep1)
