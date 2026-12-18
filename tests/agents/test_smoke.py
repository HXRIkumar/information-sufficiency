"""Tests for the offline smoke runner (Phase 5A D1) — deterministic, no API key."""

from __future__ import annotations

from pathlib import Path

from aura_proto.agents.interface import RecordedAdapter
from aura_proto.agents.smoke import MAX_SMOKE_CALLS, run_smoke
from aura_proto.common.logging_store import RecordStore
from aura_proto.common.schemas import ElicitationRecord, InfoLevel


def _store(tmp_path: Path) -> RecordStore:
    return RecordStore(tmp_path / "elicitations.jsonl")


def test_run_smoke_produces_valid_records(tmp_path: Path) -> None:
    store = _store(tmp_path)
    adapter = RecordedAdapter('{"decision": "numeric", "confidence": 0.7}')
    records = run_smoke(adapter, store=store)
    assert records  # at least one instance
    assert store.count() == len(records)  # all appended
    for rec in records:
        assert isinstance(rec, ElicitationRecord)
        assert rec.level is InfoLevel.L2
        assert rec.model_version == "recorded-0"
        assert rec.raw_prompt and "Admissible decisions" in rec.raw_prompt
        assert rec.raw_response  # raw model text snapshotted
        # JSON round-trip (immutable, reconstructible record).
        assert ElicitationRecord.model_validate_json(rec.model_dump_json()) == rec


def test_run_smoke_records_unparsed_without_dropping(tmp_path: Path) -> None:
    store = _store(tmp_path)
    adapter = RecordedAdapter("I really cannot tell")  # no admissible label
    records = run_smoke(adapter, store=store)
    assert records  # nothing dropped
    for rec in records:
        assert rec.decision is None  # unparsed → decision is None
        assert rec.raw_response == "I really cannot tell"  # raw kept verbatim


def test_run_smoke_respects_max_instances(tmp_path: Path) -> None:
    store = _store(tmp_path)
    adapter = RecordedAdapter('{"decision": "numeric", "confidence": 0.5}')
    records = run_smoke(adapter, store=store, max_instances=2)
    assert len(records) <= 2
    assert len(records) <= MAX_SMOKE_CALLS  # hard safety cap on the smoke run


def test_run_smoke_is_deterministic(tmp_path: Path) -> None:
    adapter = RecordedAdapter('{"decision": "numeric", "confidence": 0.7}')
    a = run_smoke(adapter, store=_store(tmp_path / "a"))
    b = run_smoke(adapter, store=_store(tmp_path / "b"))
    assert [r.instance_id for r in a] == [r.instance_id for r in b]
    assert [r.raw_prompt for r in a] == [r.raw_prompt for r in b]


def test_run_smoke_never_persists_a_key(tmp_path: Path) -> None:
    store = _store(tmp_path)
    run_smoke(RecordedAdapter('{"decision": "numeric", "confidence": 0.7}'), store=store)
    blob = (tmp_path / "elicitations.jsonl").read_text(encoding="utf-8")
    assert "sk-" not in blob
    assert "OPENAI_API_KEY" not in blob
    assert "api_key" not in blob.lower()
