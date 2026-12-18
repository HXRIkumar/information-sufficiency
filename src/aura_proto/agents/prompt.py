"""Fixed elicitation prompt (M-AGENT, Roadmap D1) — Phase 5A smoke harness.

A single, minimal prompt template: it states the decision type, its admissible set
``A_t`` (sourced from the frozen registry by the caller), and embeds the rendered
representation text. **No chain-of-thought engineering, no few-shot.** The exact
returned string is what the runner stores verbatim in
``ElicitationRecord.raw_prompt`` (reproducibility, MR5).

Prompt variation is a dedicated robustness ablation in a later phase (Methodology
v1 sec.16); this phase holds the prompt constant.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.common.schemas import DecisionType


def build_prompt(
    decision_type: DecisionType, admissible: Sequence[str], representation_text: str
) -> str:
    """Build the fixed elicitation prompt for one decision instance.

    Args:
        decision_type: the preprocessing decision type under test.
        admissible: the applicable ``A_t`` labels (from the frozen registry).
        representation_text: the rendered ``R_ℓ(d)`` the agent may use.
    """
    labels = ", ".join(admissible)
    return (
        f"You are choosing the single correct {decision_type.value} preprocessing "
        "decision for one tabular feature.\n"
        f"Admissible decisions (choose exactly one): {labels}.\n\n"
        "Data view:\n"
        f"{representation_text}\n\n"
        "Respond with one JSON object and nothing else, in exactly this form:\n"
        f'{{"decision": "<one of: {labels}>", "confidence": <number between 0 and 1>}}'
    )


__all__ = ["build_prompt"]
