"""Tests for the live-run budget metering (Q-PILOT-3 hard-cap enforcement)."""

from __future__ import annotations

import pytest

from aura_proto.agents.interface import AgentAdapter, parse_response
from aura_proto.evaluation.budget import (
    BudgetExceededError,
    BudgetGuardedAdapter,
    CostModel,
    usage_totals,
)

_MODEL = CostModel(input_usd_per_million=0.15, output_usd_per_million=0.60)


class _UsageStub(AgentAdapter):
    """Offline adapter that fabricates a usage entry per call (no network)."""

    def __init__(self, prompt_tokens: int = 1000, completion_tokens: int = 100) -> None:
        self.model_id = "usage-stub"
        self.model_version = "usage-stub-0"
        self.usage_log: list[dict[str, object]] = []
        self._prompt_tokens = prompt_tokens
        self._completion_tokens = completion_tokens

    def decide(self, prompt, admissible):  # noqa: ANN001, ANN201 - contract signature
        self.usage_log.append(
            {
                "kind": "decide",
                "model": self.model_id,
                "prompt_tokens": self._prompt_tokens,
                "completion_tokens": self._completion_tokens,
            }
        )
        return parse_response('{"decision": "a", "confidence": 0.5}', admissible)


def test_cost_model_math() -> None:
    # 1M input = $0.15; 1M output = $0.60.
    assert _MODEL.cost(1_000_000, 0) == pytest.approx(0.15)
    assert _MODEL.cost(0, 1_000_000) == pytest.approx(0.60)
    assert _MODEL.cost(100, 10) == pytest.approx((100 * 0.15 + 10 * 0.60) / 1e6)


def test_usage_totals_aggregates() -> None:
    log = [
        {"kind": "decide", "prompt_tokens": 100, "completion_tokens": 10},
        {"kind": "sample", "prompt_tokens": 100, "completion_tokens": 50},
    ]
    totals = usage_totals(log, _MODEL)
    assert totals["api_calls"] == 2
    assert totals["calls_by_kind"] == {"decide": 1, "sample": 1}
    assert totals["prompt_tokens"] == 200
    assert totals["completion_tokens"] == 60
    assert totals["cost_usd"] == pytest.approx(_MODEL.cost(200, 60), abs=1e-9)


def test_guard_allows_under_cap_and_stops_at_cap() -> None:
    # Each call costs 1000*0.15/1e6 + 100*0.60/1e6 = $0.00021.
    inner = _UsageStub()
    per_call = _MODEL.cost(1000, 100)
    guard = BudgetGuardedAdapter(inner, cost_model=_MODEL, cap_usd=per_call * 2.5)
    guard.decide("p", ("a",))  # spent 1x
    guard.decide("p", ("a",))  # spent 2x
    assert guard.spent_usd() == pytest.approx(per_call * 2)
    guard.decide("p", ("a",))  # 2x < cap(2.5x) → allowed; now spent 3x ≥ cap
    with pytest.raises(BudgetExceededError, match="hard budget cap"):
        guard.decide("p", ("a",))  # refused BEFORE any API work
    assert len(inner.usage_log) == 3  # the refused call never reached the inner adapter


def test_guard_checks_before_sampling_pass_and_proxies_identity() -> None:
    inner = _UsageStub()
    guard = BudgetGuardedAdapter(inner, cost_model=_MODEL, cap_usd=1e-9)  # already at cap
    assert guard.model_id == "usage-stub" and guard.model_version == "usage-stub-0"
    guard._check_budget()  # zero spend so far → fine
    guard.decide("p", ("a",))  # first call allowed (spend checked before, still 0)
    with pytest.raises(BudgetExceededError):
        guard.sample("p", ("a",), k=3, render_seed=0)
    assert len(inner.usage_log) == 1  # sampling pass never ran


def test_guard_rejects_nonpositive_cap() -> None:
    with pytest.raises(ValueError, match="cap_usd"):
        BudgetGuardedAdapter(_UsageStub(), cost_model=_MODEL, cap_usd=0.0)
