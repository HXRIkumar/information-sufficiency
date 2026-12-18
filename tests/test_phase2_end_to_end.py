"""Phase 2 end-to-end target.

one synthetic dataset (reproducible)  →  generated decision instances
(InstanceRecord with planted regime/conflict/known-correct labels)  →  records
persisted to the append-only store and read back, deterministically.
"""

from __future__ import annotations

from pathlib import Path

from aura_proto.common.logging_store import RecordStore
from aura_proto.common.schemas import Arm, Provenance
from aura_proto.datasets import DatasetRegistry, generate_cell_suite
from aura_proto.instances import enumerate_instances


def test_phase2_pipeline(tmp_path: Path) -> None:
    # 1. Generate one reproducible synthetic dataset spanning the three cells.
    suite = generate_cell_suite(base_seed=0)
    assert suite.dataset.content_hash == generate_cell_suite(base_seed=0).dataset.content_hash

    # 2. Register it (content-addressed version tracking).
    registry = DatasetRegistry()
    version = registry.register(suite.dataset)
    assert registry.version_of("synthetic_cells") == version

    # 3. Enumerate decision instances carrying planted truth.
    provenance = Provenance(config_hash=version, code_version="phase2-e2e")
    generated = enumerate_instances(suite.dataset, provenance=provenance, planted=suite.planted)
    assert len(generated) == 3

    # 4. Persist to two append-only streams joined by instance_id (truth/measurement split).
    instance_store = RecordStore(tmp_path / "instances.jsonl")
    manifest_store = RecordStore(tmp_path / "planted_truth.jsonl")
    instance_store.append_many(g.instance for g in generated)
    manifest_store.append_many(g.planted for g in generated if g.planted is not None)

    assert instance_store.count() == 3
    assert manifest_store.count() == 3

    # 5. Read back and confirm the join holds and labels survive the round-trip.
    instances = list(instance_store.read_raw())
    manifest = {row["instance_id"]: row for row in manifest_store.read_raw()}
    assert {row["instance_id"] for row in instances} == set(manifest)

    cells = {(m["planted"]["regime"], m["planted"]["conflict"]) for m in manifest.values()}
    assert cells == {("PD", "agree"), ("DC", "agree"), ("DC", "conflict")}

    for row in instances:
        assert row["arm"] == Arm.SYNTHETIC.value
        assert row["record_type"] == "instance"
        assert manifest[row["instance_id"]]["planted"]["known_correct"]
