"""Tests for the fixed elicitation prompt (Phase 5A D1)."""

from __future__ import annotations

from aura_proto.agents.prompt import build_prompt
from aura_proto.common.schemas import DecisionType

_ADMISSIBLE = ("numeric", "categorical", "datetime", "boolean", "drop")


def test_prompt_states_decision_type_and_admissible() -> None:
    p = build_prompt(DecisionType.TYPE_INFERENCE, _ADMISSIBLE, "DATA")
    assert "type_inference" in p
    for label in _ADMISSIBLE:
        assert label in p


def test_prompt_embeds_representation_verbatim() -> None:
    rep = "level: L2\ncolumns:\n  - x [float]"
    p = build_prompt(DecisionType.TRANSFORM, ("none", "log"), rep)
    assert rep in p


def test_prompt_requests_json_decision_and_confidence() -> None:
    p = build_prompt(DecisionType.ENCODING, ("one_hot", "ordinal"), "DATA")
    assert '"decision"' in p and '"confidence"' in p


def test_prompt_is_minimal_no_cot_no_fewshot() -> None:
    p = build_prompt(DecisionType.ENCODING, ("one_hot", "ordinal"), "DATA").lower()
    for banned in ("step by step", "step-by-step", "think", "reasoning", "example", "for instance"):
        assert banned not in p
