"""Tests for the oracle candidate enumerator (reuses the frozen Phase 2 taxonomy)."""

from __future__ import annotations

from aura_proto.common.schemas import DecisionType, IndeterminacyReason
from aura_proto.instances.decisions import CANONICAL_A_T, FeatureContext
from aura_proto.oracle.candidates import enumerate_candidates


def _numeric_ctx(**kw: object) -> FeatureContext:
    base: dict[str, object] = {
        "feature": "x",
        "dtype": "float",
        "is_numeric": True,
        "is_categorical": False,
        "has_missing": False,
        "has_target": False,
        "all_positive": True,
    }
    base.update(kw)
    return FeatureContext(**base)  # type: ignore[arg-type]


def _categorical_ctx(**kw: object) -> FeatureContext:
    base: dict[str, object] = {
        "feature": "c",
        "dtype": "str",
        "is_numeric": False,
        "is_categorical": True,
        "has_missing": False,
        "has_target": False,
        "all_positive": None,
    }
    base.update(kw)
    return FeatureContext(**base)  # type: ignore[arg-type]


def test_canonical_set_is_the_frozen_a_t() -> None:
    cs = enumerate_candidates(DecisionType.TRANSFORM, "x", _numeric_ctx())
    # The adapter reuses the Phase 2 frozen taxonomy verbatim.
    assert cs.canonical == CANONICAL_A_T[DecisionType.TRANSFORM]


def test_applicability_is_reflected_in_admissible() -> None:
    # log excluded without positivity; target excluded without a target.
    transform = enumerate_candidates(DecisionType.TRANSFORM, "x", _numeric_ctx(all_positive=False))
    assert "log" not in transform.admissible and "log" in transform.canonical
    encoding = enumerate_candidates(DecisionType.ENCODING, "c", _categorical_ctx(has_target=False))
    assert "target" not in encoding.admissible


def test_comparative_instance() -> None:
    cs = enumerate_candidates(DecisionType.TRANSFORM, "x", _numeric_ctx())
    assert cs.comparative is True
    assert cs.indeterminacy_reason is IndeterminacyReason.NONE
    assert len(cs.admissible) >= 2


def test_non_comparative_when_inapplicable() -> None:
    # transform does not apply to a categorical feature -> empty -> non-comparative.
    cs = enumerate_candidates(DecisionType.TRANSFORM, "c", _categorical_ctx())
    assert cs.admissible == ()
    assert cs.comparative is False
    assert cs.indeterminacy_reason is IndeterminacyReason.INSUFFICIENT_A_T
