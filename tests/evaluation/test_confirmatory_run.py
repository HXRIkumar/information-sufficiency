"""Offline tests for the confirmatory run helpers (no API call anywhere)."""

from __future__ import annotations

import pytest

from aura_proto.agents.interface import parse_response
from aura_proto.evaluation.budget import BudgetExceededError
from aura_proto.evaluation.confirmatory_run import (
    HARD_CAP_USD,
    K_REPETITIONS,
    K_SAMPLES,
    REPLICATES,
    RetryingAdapter,
    main,
)


def _transient_error():
    import httpx
    import openai

    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx.Response(429, request=request)
    return openai.RateLimitError("rate limited", response=response, body=None)


class _FlakyAdapter:
    """Fails with scripted errors, then succeeds (offline)."""

    def __init__(self, errors: list[Exception]) -> None:
        self.model_id = "flaky"
        self.model_version = "flaky-0"
        self._errors = list(errors)
        self.calls = 0

    def decide(self, prompt, admissible):  # noqa: ANN001, ANN201 - contract signature
        self.calls += 1
        if self._errors:
            raise self._errors.pop(0)
        return parse_response('{"decision": "a", "confidence": 0.5}', admissible)


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("aura_proto.evaluation.confirmatory_run.time.sleep", lambda _s: None)


def test_ratified_parameters() -> None:
    assert HARD_CAP_USD == 5.00
    assert REPLICATES == 24 and K_REPETITIONS == 2 and K_SAMPLES == 10


def test_retry_recovers_from_transient_errors() -> None:
    inner = _FlakyAdapter([_transient_error(), _transient_error()])
    adapter = RetryingAdapter(inner)
    result = adapter.decide("p", ("a",))
    assert result.decision_label == "a"
    assert inner.calls == 3
    assert adapter.retries_used == 2


def test_retry_does_not_touch_non_transient_errors() -> None:
    inner = _FlakyAdapter([ValueError("research-validity defect")])
    adapter = RetryingAdapter(inner)
    with pytest.raises(ValueError, match="defect"):
        adapter.decide("p", ("a",))
    assert inner.calls == 1 and adapter.retries_used == 0


def test_retry_never_retries_budget_stops() -> None:
    inner = _FlakyAdapter([BudgetExceededError("cap reached")])
    adapter = RetryingAdapter(inner)
    with pytest.raises(BudgetExceededError):
        adapter.decide("p", ("a",))
    assert inner.calls == 1 and adapter.retries_used == 0


def test_retry_exhausts_and_reraises() -> None:
    inner = _FlakyAdapter([_transient_error() for _ in range(5)])
    adapter = RetryingAdapter(inner, attempts=3)
    import openai

    with pytest.raises(openai.RateLimitError):
        adapter.decide("p", ("a",))
    assert inner.calls == 3 and adapter.retries_used == 2


def test_plan_mode_is_offline_and_reports_the_ratified_envelope(capsys) -> None:  # noqa: ANN001
    assert main(["--plan"]) == 0
    out = capsys.readouterr().out
    assert '"pre_flight_plan"' in out
    assert '"instances": 144' in out
    assert '"total_chat_completions": 1728' in out
