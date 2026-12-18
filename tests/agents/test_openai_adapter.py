"""Tests for the OpenAI adapter (Phase 5A D1).

Offline by default: construction/config tests use a fake key string in the
environment only (never a real key, never `sk-`). The live API test is SKIPPED
unless both ``OPENAI_API_KEY`` is set AND ``RUN_LIVE`` is set, so ``pytest`` is
green and free without a key.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from aura_proto.agents.openai_adapter import (
    DEFAULT_MODEL,
    OpenAIAdapter,
    resolve_model,
)

_FAKE_KEY = "unit-test-fake-not-a-real-key"  # deliberately no `sk-` prefix


def test_missing_key_raises_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY is not set"):
        OpenAIAdapter()


def test_resolve_model_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AURA_OPENAI_MODEL", raising=False)
    assert resolve_model() == DEFAULT_MODEL


def test_resolve_model_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AURA_OPENAI_MODEL", "gpt-test-2099-01-01")
    assert resolve_model() == "gpt-test-2099-01-01"


def test_adapter_pins_model_version_without_network(monkeypatch: pytest.MonkeyPatch) -> None:
    # Construction reads the env only; no API call is made (decide() is not called).
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    monkeypatch.setenv("AURA_OPENAI_MODEL", "gpt-test-2099-01-01")
    adapter = OpenAIAdapter()
    assert adapter.model_id == "gpt-test-2099-01-01"
    assert adapter.model_version == "gpt-test-2099-01-01"  # exact pinned version recorded


# --- offline fake-SDK tests (no network; the lazy `import openai` gets a stub) -----


class _FakeMessage:
    def __init__(self, content: str) -> None:
        self.content = content


class _FakeChoice:
    def __init__(self, content: str) -> None:
        self.message = _FakeMessage(content)


class _FakeUsage:
    def __init__(self, prompt_tokens: int, completion_tokens: int) -> None:
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens


class _FakeResponse:
    def __init__(self, contents: list[str]) -> None:
        self.choices = [_FakeChoice(c) for c in contents]
        self.usage = _FakeUsage(100, 10 * len(contents))
        self.system_fingerprint = "fp_test"


class _FakeCompletions:
    def __init__(self, contents: list[str]) -> None:
        self._contents = contents
        self.calls: list[dict] = []

    def create(self, **kwargs):  # noqa: ANN003, ANN201 - mimics the SDK surface
        self.calls.append(kwargs)
        n = int(kwargs.get("n", 1))
        return _FakeResponse(self._contents[:n] if n > 1 else self._contents[:1])


def _install_fake_openai(monkeypatch: pytest.MonkeyPatch, contents: list[str]) -> _FakeCompletions:
    import sys
    import types

    completions = _FakeCompletions(contents)

    class _FakeChat:
        def __init__(self) -> None:
            self.completions = completions

    class _FakeClient:
        def __init__(self, *, api_key: str) -> None:
            assert api_key  # the adapter must pass its in-memory key
            self.chat = _FakeChat()

    module = types.ModuleType("openai")
    module.OpenAI = _FakeClient  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "openai", module)
    return completions


def test_decide_logs_usage_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    fake = _install_fake_openai(monkeypatch, ['{"decision": "a", "confidence": 0.9}'])
    adapter = OpenAIAdapter(model="test-model")
    result = adapter.decide("prompt", ("a", "b"))
    assert result.decision_label == "a" and result.parsed is True
    assert fake.calls[0]["temperature"] == 0  # decision pass unchanged
    assert len(adapter.usage_log) == 1
    entry = adapter.usage_log[0]
    assert entry["kind"] == "decide"
    assert entry["prompt_tokens"] == 100 and entry["completion_tokens"] == 10


def test_sample_draws_k_at_temperature_above_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    contents = ['{"decision": "a"}', '{"decision": "b"}', "no idea"]
    fake = _install_fake_openai(monkeypatch, contents)
    adapter = OpenAIAdapter(model="test-model")
    results = adapter.sample("prompt", ("a", "b"), k=3, render_seed=12345)
    assert [r.decision_label for r in results] == ["a", "b", None]  # unparsed kept, no crash
    call = fake.calls[0]
    assert call["n"] == 3
    assert call["temperature"] == OpenAIAdapter.SAMPLING_TEMPERATURE > 0  # A-PILOT-1
    assert call["seed"] == 12345 % (2**31)
    assert adapter.usage_log[0]["kind"] == "sample"


def test_sample_zero_k_makes_no_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    fake = _install_fake_openai(monkeypatch, ['{"decision": "a"}'])
    adapter = OpenAIAdapter(model="test-model")
    assert adapter.sample("prompt", ("a",), k=0, render_seed=0) == []
    assert fake.calls == [] and adapter.usage_log == []


def test_adapter_satisfies_sampling_protocol_and_usage_log_is_key_free(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    from aura_proto.pilot.elicitation import SupportsSampling

    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    _install_fake_openai(monkeypatch, ['{"decision": "a"}'])
    adapter = OpenAIAdapter(model="test-model")
    assert isinstance(adapter, SupportsSampling)  # structural: no protocol import in agents/
    adapter.decide("prompt", ("a",))
    blob = json.dumps(adapter.usage_log)
    assert _FAKE_KEY not in blob and "sk-" not in blob and "api_key" not in blob.lower()


_RUN_LIVE = bool(os.environ.get("OPENAI_API_KEY")) and bool(os.environ.get("RUN_LIVE"))


@pytest.mark.skipif(not _RUN_LIVE, reason="live API test: set OPENAI_API_KEY and RUN_LIVE to run")
def test_live_smoke_runs_end_to_end(tmp_path: Path) -> None:  # pragma: no cover - live only
    from aura_proto.agents.openai_adapter import load_dotenv_if_available
    from aura_proto.agents.smoke import run_smoke
    from aura_proto.common.logging_store import RecordStore

    load_dotenv_if_available()
    store = RecordStore(tmp_path / "live.jsonl")
    records = run_smoke(OpenAIAdapter(), store=store, max_instances=3)
    assert records and store.count() == len(records)
    for rec in records:
        assert rec.raw_response  # a real model produced text
        assert rec.model_version  # the pinned snapshot is recorded
