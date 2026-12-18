"""Multi-instance, multi-level elicitation runner (E1) — Phase 5B pilot plumbing.

Generalizes the Phase 5A smoke path: for each enumerated decision instance, render
it at the primary information levels ``{L0, L2, L3}`` (Pilot Spec §4; the frozen
``RepresentationBuilder``) and elicit a single-shot decision via an **injected**
:class:`~aura_proto.agents.interface.AgentAdapter`. One immutable
:class:`~aura_proto.common.schemas.ElicitationRecord` is emitted per
``(instance, level)`` via the append-only ``RecordStore``, snapshotting the exact
prompt and raw response verbatim (reproducibility MR5).

Optionally (``k_samples>0``) a separate self-consistency **sampling pass** of ``k``
draws is run per ``(instance, level)`` and stored on the same record's
``self_consistency_samples`` (E2). Everything is a deterministic function of
``(suite, base_seed, levels, adapter)``: same inputs ⇒ identical run.

The adapter defaults to nothing — callers inject one. Offline tests inject
``pilot.testing.StubAdapter``; the live ``OpenAIAdapter`` remains usable by injection
but is **not** invoked in this phase. This module is measurement-side: it imports no
``oracle``/``labeling`` code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aura_proto.agents.prompt import build_prompt
from aura_proto.common.hashing import content_hash
from aura_proto.common.provenance import code_version
from aura_proto.common.schemas import ElicitationRecord, Provenance
from aura_proto.common.seeds import SeedRegistry
from aura_proto.datasets.synthetic import generate_cell_suite
from aura_proto.instances import enumerate_instances
from aura_proto.pilot.elicitation import draw_samples, sample_labels
from aura_proto.representation import RepresentationBuilder
from aura_proto.representation.levels import PRIMARY_LEVELS

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.agents.interface import AgentAdapter
    from aura_proto.common.logging_store import RecordStore
    from aura_proto.common.schemas import InfoLevel
    from aura_proto.datasets.synthetic import SyntheticDataset


def run_pilot(
    adapter: AgentAdapter,
    *,
    store: RecordStore,
    suite: SyntheticDataset | None = None,
    levels: Sequence[InfoLevel] = PRIMARY_LEVELS,
    base_seed: int = 0,
    max_instances: int | None = None,
    k_samples: int = 0,
    repetition: int = 0,
) -> list[ElicitationRecord]:
    """Run the offline pilot elicitation; return (and store) the elicitation records.

    Args:
        adapter: injected agent adapter (offline ``StubAdapter`` in tests).
        store: append-only store for the produced ``ElicitationRecord``s.
        suite: the synthetic cell suite; defaults to ``generate_cell_suite``.
        levels: information levels to elicit at (default primary ``{L0, L2, L3}``).
        base_seed: seeds dataset generation and the deterministic render/sample seeds.
        max_instances: optional cap on the number of instances (all by default).
        k_samples: size of the self-consistency sampling pass (``0`` ⇒ none).
        repetition: index stamped on the records for independent repeated runs (K).
            The rendered prompt is a pure function of ``(dataset, feature, level,
            render_seed)`` and deliberately identical across repetitions, so K
            repetitions isolate *model* variance; only the sampling-pass seed stream
            varies with the repetition.
    """
    suite = suite if suite is not None else generate_cell_suite(base_seed=base_seed)
    levels = tuple(levels)
    provenance = Provenance(
        config_hash=content_hash(
            {
                "harness": "phase5b-pilot",
                "dataset": suite.dataset.content_hash,
                "levels": [level.value for level in levels],
                "model_version": adapter.model_version,
                "k_samples": k_samples,
            }
        ),
        code_version=code_version(),
    )
    generated = enumerate_instances(suite.dataset, provenance=provenance, planted=suite.planted)
    if max_instances is not None:
        generated = generated[:max_instances]
    builder = RepresentationBuilder(suite.dataset)
    seeds = SeedRegistry(base=base_seed)

    records: list[ElicitationRecord] = []
    for gi in generated:
        instance = gi.instance
        for level in levels:
            render_seed = seeds.seed_for(f"render:{instance.instance_id}:{level.value}")
            representation = builder.build(instance.feature, level, render_seed=render_seed)
            prompt = build_prompt(
                instance.decision_type, gi.admissible, representation.render_text()
            )
            result = adapter.decide(prompt, gi.admissible)  # decision pass (single-shot)
            samples = (
                draw_samples(
                    adapter,
                    prompt,
                    gi.admissible,
                    k=k_samples,
                    render_seed=seeds.seed_for(
                        f"sample:{instance.instance_id}:{level.value}:{repetition}"
                    ),
                )
                if k_samples > 0
                else []
            )
            record = ElicitationRecord(
                provenance=provenance,
                instance_id=instance.instance_id,
                level=level,
                model=adapter.model_id,
                model_version=adapter.model_version,
                render_seed=render_seed,
                repetition=repetition,
                raw_prompt=prompt,  # exact prompt, verbatim
                raw_response=result.raw_output,  # raw model text, verbatim (no key/headers)
                decision=result.decision_label,  # None when unparsed — recorded, not dropped
                confidence=result.confidence,  # verbalized confidence signal
                self_consistency_samples=sample_labels(samples),  # sampling-pass labels
            )
            store.append(record)
            records.append(record)
    return records


__all__ = ["run_pilot"]
