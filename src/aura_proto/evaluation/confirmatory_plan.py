"""Confirmatory-study sizing + cost estimate (offline; zero API calls).

Builds the proposed confirmatory scope's prompts from the actual implementation
(representative replicate per cell family × levels) and estimates tokens using the
**measured pilot calibration** rather than a chars/4 guess (pilot lesson N16):

- the 2026-07-02 pilot's prompt corpus measured **26,235 actual prompt tokens per
  pass** over prompts totalling ≈ 47,032 characters (`runs/pilot_live_2026-07-02/
  plan.json` + `usage.json`) → **0.5578 tokens/char** on this exact model and prompt
  distribution (numeric-table heavy);
- actual completions averaged ≈ 14.4 tokens; 20 is used as a margin.

The estimate feeds the budget-envelope proposal in
`docs/decisions/Confirmatory_Study_Design_v1.md` — it authorizes nothing by itself.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from aura_proto.agents.prompt import build_prompt
from aura_proto.common.schemas import Provenance
from aura_proto.common.seeds import SeedRegistry
from aura_proto.confirmatory.suite import DEFAULT_N_ROWS, FAMILIES, build_family
from aura_proto.evaluation.budget import CostModel
from aura_proto.evaluation.live_run import COST_MODEL
from aura_proto.instances import enumerate_instances
from aura_proto.representation import RepresentationBuilder
from aura_proto.representation.levels import PRIMARY_LEVELS

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.common.schemas import InfoLevel

# Measured pilot calibration (see module docstring for provenance).
PILOT_TOKENS_PER_CHAR = 26_235 / 47_032
PILOT_COMPLETION_TOKENS = 20  # measured ≈ 14.4; margin applied

# Proposed confirmatory envelope (for ratification — not authorized by this module).
PROPOSED_REPLICATES_PER_FAMILY = 24
PROPOSED_K_REPETITIONS = 2
PROPOSED_K_SAMPLES = 10
PROPOSED_HARD_CAP_USD = 5.00


def _family_prompt_chars(
    family: str, *, levels: Sequence[InfoLevel], n_rows: int
) -> dict[str, int]:
    """Per-level prompt sizes (chars) for one representative replicate of ``family``."""
    suite = build_family(family, 0, n_rows=n_rows)
    generated = enumerate_instances(
        suite.dataset, provenance=Provenance(config_hash="confirmatory-plan"), planted=suite.planted
    )
    gi = next(g for g in generated if g.planted is not None)
    builder = RepresentationBuilder(suite.dataset)
    seeds = SeedRegistry(base=0)
    sizes: dict[str, int] = {}
    for level in levels:
        render_seed = seeds.seed_for(f"render:{gi.instance.instance_id}:{level.value}")
        representation = builder.build(gi.instance.feature, level, render_seed=render_seed)
        prompt = build_prompt(
            gi.instance.decision_type, gi.admissible, representation.render_text()
        )
        sizes[level.value] = len(prompt)
    return sizes


def build_confirmatory_plan(
    *,
    replicates_per_family: int = PROPOSED_REPLICATES_PER_FAMILY,
    levels: Sequence[InfoLevel] = PRIMARY_LEVELS,
    repetitions: int = PROPOSED_K_REPETITIONS,
    k_samples: int = PROPOSED_K_SAMPLES,
    n_rows: int = DEFAULT_N_ROWS,
    cost_model: CostModel = COST_MODEL,
    hard_cap_usd: float = PROPOSED_HARD_CAP_USD,
) -> dict:
    """Sizing + tokenizer-calibrated cost estimate for the proposed confirmatory run."""
    per_family = {
        family: _family_prompt_chars(family, levels=levels, n_rows=n_rows) for family in FAMILIES
    }
    families = len(per_family)
    instances = families * replicates_per_family
    pairs = instances * len(levels)
    decision_calls = pairs * repetitions
    sampling_calls = pairs * repetitions if k_samples > 0 else 0
    completions = decision_calls + sampling_calls * k_samples

    # Prompt chars scale linearly in replicates (same generator/n_rows per family).
    chars_per_pass = sum(sum(sizes.values()) for sizes in per_family.values())
    chars_total_per_pass = chars_per_pass * replicates_per_family
    passes = repetitions * (2 if k_samples > 0 else 1)
    input_tokens = math.ceil(chars_total_per_pass * PILOT_TOKENS_PER_CHAR) * passes
    output_tokens = completions * PILOT_COMPLETION_TOKENS
    estimated_cost = cost_model.cost(input_tokens, output_tokens)
    return {
        "families": sorted(per_family),
        "replicates_per_family": replicates_per_family,
        "instances": instances,
        "levels": [level.value for level in levels],
        "repetitions_K": repetitions,
        "k_samples": k_samples,
        "n_rows": n_rows,
        "planned_api_calls": {
            "decision": decision_calls,
            "sampling": sampling_calls,
            "total_chat_completions": decision_calls + sampling_calls,
        },
        "planned_completions_returned": completions,
        "estimated_tokens": {
            "calibration": "measured pilot ratio "
            f"{PILOT_TOKENS_PER_CHAR:.4f} tokens/char; {PILOT_COMPLETION_TOKENS} tok/completion",
            "prompt_chars_per_pass": chars_total_per_pass,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
        },
        "per_family_prompt_chars": per_family,
        "estimated_cost_usd": round(estimated_cost, 4),
        "proposed_hard_cap_usd": hard_cap_usd,
        "estimate_within_proposed_cap": estimated_cost < hard_cap_usd,
    }


__all__ = [
    "PILOT_COMPLETION_TOKENS",
    "PILOT_TOKENS_PER_CHAR",
    "PROPOSED_HARD_CAP_USD",
    "PROPOSED_K_REPETITIONS",
    "PROPOSED_K_SAMPLES",
    "PROPOSED_REPLICATES_PER_FAMILY",
    "build_confirmatory_plan",
]
