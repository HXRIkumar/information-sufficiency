"""Smoke runner (M-AGENT × M-REP × M-LOG, Roadmap D1) — Phase 5A.

The minimal end-to-end measurement path: take a handful of synthetic decision
instances from the existing discoverable cell suite, render each at one information
level (default L2), query an injected :class:`~aura_proto.agents.interface.AgentAdapter`
with the fixed prompt, and store one immutable
:class:`~aura_proto.common.schemas.ElicitationRecord` per instance via the
append-only :class:`~aura_proto.common.logging_store.RecordStore`.

This proves the pipeline *runs* and produces valid records. It does **not** score
the agent against the oracle, compute any hypothesis, do self-consistency, or touch
real data — all out of scope for Phase 5A. The adapter is injected so the path is
offline-deterministic with a recorded adapter and live with the OpenAI adapter.

Measurement-side: this module must not import ``oracle``/``labeling``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aura_proto.agents.prompt import build_prompt
from aura_proto.common.hashing import content_hash
from aura_proto.common.provenance import code_version
from aura_proto.common.schemas import ElicitationRecord, InfoLevel, Provenance
from aura_proto.common.seeds import SeedRegistry
from aura_proto.datasets.synthetic import generate_cell_suite
from aura_proto.instances import enumerate_instances
from aura_proto.representation import RepresentationBuilder

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.agents.interface import AgentAdapter
    from aura_proto.common.logging_store import RecordStore

# Hard cap so the smoke run stays tiny (plumbing, not data): never exceed this many
# adapter calls regardless of the requested instance count.
MAX_SMOKE_CALLS = 20


def run_smoke(
    adapter: AgentAdapter,
    *,
    store: RecordStore,
    base_seed: int = 0,
    level: InfoLevel = InfoLevel.L2,
    max_instances: int = 6,
) -> list[ElicitationRecord]:
    """Run the smoke harness over a few discoverable cells; return the stored records.

    Args:
        adapter: the agent adapter to query (recorded for offline tests; OpenAI live).
        store: append-only record store for the produced ``ElicitationRecord``s.
        base_seed: seeds dataset generation and the (deterministic) render seeds.
        level: the single information level rendered (default L2).
        max_instances: requested instance count, capped at :data:`MAX_SMOKE_CALLS`.
    """
    n = min(max_instances, MAX_SMOKE_CALLS)
    suite = generate_cell_suite(base_seed=base_seed)
    provenance = Provenance(
        config_hash=content_hash(
            {
                "harness": "phase5a-smoke",
                "dataset": suite.dataset.content_hash,
                "level": level.value,
                "model_version": adapter.model_version,
            }
        ),
        code_version=code_version(),
    )
    generated = enumerate_instances(suite.dataset, provenance=provenance, planted=suite.planted)[:n]
    builder = RepresentationBuilder(suite.dataset)
    seeds = SeedRegistry(base=base_seed)

    records: list[ElicitationRecord] = []
    for gi in generated:
        instance = gi.instance
        render_seed = seeds.seed_for(f"render:{instance.instance_id}:{level.value}")
        representation = builder.build(instance.feature, level, render_seed=render_seed)
        prompt = build_prompt(instance.decision_type, gi.admissible, representation.render_text())
        result = adapter.decide(prompt, gi.admissible)  # never raises on parse failure
        record = ElicitationRecord(
            provenance=provenance,
            instance_id=instance.instance_id,
            level=level,
            model=adapter.model_id,
            model_version=adapter.model_version,
            render_seed=render_seed,
            raw_prompt=prompt,  # exact prompt, verbatim
            raw_response=result.raw_output,  # raw model text, verbatim (no key/headers)
            decision=result.decision_label,  # None when unparsed — recorded, not dropped
            confidence=result.confidence,
        )
        store.append(record)
        records.append(record)
    return records


__all__ = ["MAX_SMOKE_CALLS", "run_smoke"]
