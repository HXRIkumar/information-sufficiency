"""Tests for the append-only record store and the run context."""

from __future__ import annotations

import json
from pathlib import Path

from aura_proto.common.config import RunConfig
from aura_proto.common.logging_store import RecordStore
from aura_proto.common.run_context import RunContext
from aura_proto.common.schemas import (
    Arm,
    DecisionType,
    InstanceRecord,
    Provenance,
)


def _instance(idx: int) -> InstanceRecord:
    return InstanceRecord(
        provenance=Provenance(config_hash="h"),
        instance_id=f"i{idx}",
        arm=Arm.SYNTHETIC,
        decision_type=DecisionType.IMPUTATION,
        feature=f"col{idx}",
        dataset_id="d1",
    )


def test_append_and_read_roundtrip(tmp_path: Path) -> None:
    store = RecordStore(tmp_path / "rec.jsonl")
    store.append(_instance(1))
    store.append(_instance(2))
    rows = list(store.read_raw())
    assert len(rows) == 2
    assert rows[0]["instance_id"] == "i1"
    assert rows[1]["record_type"] == "instance"


def test_append_is_additive_not_overwriting(tmp_path: Path) -> None:
    store = RecordStore(tmp_path / "rec.jsonl")
    store.append(_instance(1))
    store.append(_instance(2))
    store.append(_instance(3))
    assert store.count() == 3  # appends accumulate; nothing is overwritten


def test_append_many_and_filter(tmp_path: Path) -> None:
    store = RecordStore(tmp_path / "rec.jsonl")
    written = store.append_many([_instance(i) for i in range(5)])
    assert written == 5
    matched = store.read_where(lambda r: r["instance_id"] in {"i0", "i4"})
    assert {r["instance_id"] for r in matched} == {"i0", "i4"}


def test_read_missing_file_is_empty(tmp_path: Path) -> None:
    store = RecordStore(tmp_path / "does_not_exist.jsonl")
    assert list(store.read_raw()) == []
    assert store.count() == 0


def test_run_context_creates_run_dir_and_store(tmp_path: Path) -> None:
    cfg = RunConfig(name="ctx", experiment="E1", seeds={"base": 3})
    ctx = RunContext(cfg, runs_root=tmp_path)
    assert ctx.dir.is_dir()
    assert ctx.dir.name == ctx.run_id
    assert ctx.seeds.base == 3

    store = ctx.store("elicitations")
    store.append(_instance(1))
    assert store.count() == 1


def test_run_context_run_id_matches_config_hash(tmp_path: Path) -> None:
    cfg = RunConfig(name="ctx", experiment="E1")
    ctx_a = RunContext(cfg, runs_root=tmp_path / "a")
    ctx_b = RunContext(cfg, runs_root=tmp_path / "b")
    # Same config -> same content-addressed run id, regardless of root.
    assert ctx_a.run_id == ctx_b.run_id


def test_run_context_writes_provenance(tmp_path: Path) -> None:
    cfg = RunConfig(name="ctx", experiment="E1")
    ctx = RunContext(cfg, runs_root=tmp_path)
    out = ctx.write_provenance()
    assert out.exists()
    snap = json.loads(out.read_text(encoding="utf-8"))
    assert snap["run_id"] == ctx.run_id
    assert snap["config"]["name"] == "ctx"
    assert "environment" in snap and "python" in snap["environment"]
