"""Tests for the E1 multi-instance, multi-level elicitation runner (Phase 5B, offline)."""

from __future__ import annotations

from pathlib import Path

from aura_proto.common.logging_store import RecordStore
from aura_proto.common.schemas import ElicitationRecord, InfoLevel
from aura_proto.pilot.runner import run_pilot
from aura_proto.pilot.testing import StubAdapter
from aura_proto.representation.levels import PRIMARY_LEVELS


def _store(tmp_path: Path, name: str = "elic.jsonl") -> RecordStore:
    return RecordStore(tmp_path / name)


def test_run_pilot_covers_instances_x_primary_levels(tmp_path: Path) -> None:
    store = _store(tmp_path)
    records = run_pilot(StubAdapter(confidence=0.7), store=store)
    # The discoverable cell suite has three planted instances × three primary levels.
    assert len(records) == 9
    assert store.count() == len(records)
    assert {r.level for r in records} == set(PRIMARY_LEVELS)
    for rec in records:
        assert isinstance(rec, ElicitationRecord)
        assert rec.raw_prompt and "Admissible decisions" in rec.raw_prompt
        assert rec.raw_response  # raw model text snapshotted verbatim
        assert rec.decision is not None  # stub picks an admissible label
        assert rec.confidence == 0.7
        # JSON round-trip (immutable, reconstructible record).
        assert ElicitationRecord.model_validate_json(rec.model_dump_json()) == rec


def test_run_pilot_is_deterministic(tmp_path: Path) -> None:
    adapter = StubAdapter(sample_distribution={"x": 1.0, "y": 2.0})
    a = run_pilot(adapter, store=_store(tmp_path, "a"), k_samples=6)
    b = run_pilot(adapter, store=_store(tmp_path, "b"), k_samples=6)
    assert [r.instance_id for r in a] == [r.instance_id for r in b]
    assert [r.raw_prompt for r in a] == [r.raw_prompt for r in b]
    assert [r.render_seed for r in a] == [r.render_seed for r in b]
    assert [r.self_consistency_samples for r in a] == [r.self_consistency_samples for r in b]


def test_run_pilot_stores_sampling_pass(tmp_path: Path) -> None:
    records = run_pilot(StubAdapter(), store=_store(tmp_path), k_samples=5)
    assert records
    for rec in records:
        assert len(rec.self_consistency_samples) == 5


def test_run_pilot_no_sampling_by_default(tmp_path: Path) -> None:
    records = run_pilot(StubAdapter(), store=_store(tmp_path))
    assert all(rec.self_consistency_samples == [] for rec in records)


def test_run_pilot_respects_max_instances_and_levels(tmp_path: Path) -> None:
    records = run_pilot(
        StubAdapter(),
        store=_store(tmp_path),
        levels=(InfoLevel.L2,),
        max_instances=2,
    )
    assert len(records) == 2  # 2 instances × 1 level
    assert {r.level for r in records} == {InfoLevel.L2}


def test_run_pilot_never_persists_a_key(tmp_path: Path) -> None:
    run_pilot(StubAdapter(), store=_store(tmp_path), k_samples=3)
    blob = (tmp_path / "elic.jsonl").read_text(encoding="utf-8")
    assert "sk-" not in blob
    assert "OPENAI_API_KEY" not in blob
    assert "api_key" not in blob.lower()
