"""Measurement-track integration: Phase 2 instances → Phase 3 representations.

Demonstrates the intended seam: a synthetic dataset yields decision instances
(C2), and each instance's feature is rendered at every information level (C3+C4),
with the render seed sourced from the Phase 1 :class:`SeedRegistry`.
"""

from __future__ import annotations

from aura_proto.common.schemas import InfoLevel, Provenance
from aura_proto.common.seeds import SeedRegistry
from aura_proto.datasets import generate_cell_suite
from aura_proto.instances import enumerate_instances
from aura_proto.representation import RepresentationBuilder


def test_every_instance_renders_at_every_level() -> None:
    suite = generate_cell_suite(base_seed=0, n_rows=60)
    instances = enumerate_instances(
        suite.dataset, provenance=Provenance(config_hash="integration"), planted=suite.planted
    )
    builder = RepresentationBuilder(suite.dataset, sample_size=8)
    seeds = SeedRegistry(base=0)

    for gi in instances:
        feature = gi.instance.feature
        # The render seed is drawn from the deterministic seed registry (Phase 1).
        render_seed = seeds.seed_for(f"render:{gi.instance.instance_id}")
        for level in InfoLevel:
            rep = builder.build(feature, level, render_seed=render_seed)
            assert rep.feature == feature
            assert rep.dataset_version == suite.dataset.content_hash
            # The feature under decision is always identifiable (by name, or index at L4).
            assert any(c.is_feature for c in rep.columns)
            if level is InfoLevel.L4:
                assert feature not in rep.render_text()
            else:
                assert feature in rep.render_text()


def test_rendering_is_reproducible_under_same_registry() -> None:
    suite = generate_cell_suite(base_seed=0, n_rows=60)
    builder = RepresentationBuilder(suite.dataset, sample_size=8)

    def render_all() -> list[str]:
        seeds = SeedRegistry(base=7)
        out: list[str] = []
        for feature in suite.dataset.metadata.column_names:
            seed = seeds.seed_for(f"render:{feature}")
            for level in InfoLevel:
                out.append(builder.build(feature, level, render_seed=seed).render_text())
        return out

    assert render_all() == render_all()
