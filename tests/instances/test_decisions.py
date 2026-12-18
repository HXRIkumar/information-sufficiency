"""Tests for the decision-type registry (C1): U1 enumeration, U2 applicability."""

from __future__ import annotations

from aura_proto.common.schemas import DecisionType
from aura_proto.instances.decisions import (
    ALL_DECISION_TYPES,
    CANONICAL_A_T,
    FeatureContext,
    admissible_decisions,
    admissible_set,
    applies_to_feature,
    is_comparative,
)

# The frozen canonical sets (Oracle Design v1 sec.4). Duplicated here intentionally:
# the registry must equal this exactly, and an accidental edit to either side fails.
_EXPECTED = {
    DecisionType.IMPUTATION: (
        "mean",
        "median",
        "mode",
        "constant_sentinel",
        "model_based",
        "drop_rows",
        "drop_column",
    ),
    DecisionType.ENCODING: ("one_hot", "ordinal", "target", "frequency", "leave_as_numeric"),
    DecisionType.OUTLIER: ("keep", "winsorize", "remove_rows", "transform"),
    DecisionType.TRANSFORM: ("none", "standardize", "min_max", "log", "power", "quantile"),
    DecisionType.TYPE_INFERENCE: ("numeric", "categorical", "datetime", "boolean", "drop"),
}


def test_u1_enumeration_is_exactly_the_frozen_taxonomy() -> None:
    assert set(CANONICAL_A_T) == set(DecisionType)
    assert set(ALL_DECISION_TYPES) == set(DecisionType)
    for decision_type, expected in _EXPECTED.items():
        assert admissible_set(decision_type) == expected


def _numeric_ctx(**overrides: object) -> FeatureContext:
    base: dict[str, object] = {
        "feature": "x",
        "dtype": "float",
        "is_numeric": True,
        "is_categorical": False,
        "has_missing": False,
        "has_target": False,
        "all_positive": True,
    }
    base.update(overrides)
    return FeatureContext(**base)  # type: ignore[arg-type]


def _categorical_ctx(**overrides: object) -> FeatureContext:
    base: dict[str, object] = {
        "feature": "c",
        "dtype": "str",
        "is_numeric": False,
        "is_categorical": True,
        "has_missing": False,
        "has_target": False,
        "all_positive": None,
    }
    base.update(overrides)
    return FeatureContext(**base)  # type: ignore[arg-type]


def test_u2_target_encoding_requires_target() -> None:
    without = admissible_decisions(DecisionType.ENCODING, _categorical_ctx(has_target=False))
    with_target = admissible_decisions(DecisionType.ENCODING, _categorical_ctx(has_target=True))
    assert "target" not in without
    assert "target" in with_target


def test_u2_log_requires_positivity() -> None:
    positive = admissible_decisions(DecisionType.TRANSFORM, _numeric_ctx(all_positive=True))
    nonpositive = admissible_decisions(DecisionType.TRANSFORM, _numeric_ctx(all_positive=False))
    unknown = admissible_decisions(DecisionType.TRANSFORM, _numeric_ctx(all_positive=None))
    assert "log" in positive
    assert "log" not in nonpositive
    assert "log" not in unknown


def test_applies_to_feature_rules() -> None:
    num = _numeric_ctx()
    cat = _categorical_ctx()
    # type inference applies to anything
    assert applies_to_feature(DecisionType.TYPE_INFERENCE, num)
    assert applies_to_feature(DecisionType.TYPE_INFERENCE, cat)
    # transforms/outliers need numeric
    assert applies_to_feature(DecisionType.TRANSFORM, num)
    assert not applies_to_feature(DecisionType.TRANSFORM, cat)
    assert applies_to_feature(DecisionType.OUTLIER, num)
    assert not applies_to_feature(DecisionType.OUTLIER, cat)
    # encoding needs categorical
    assert applies_to_feature(DecisionType.ENCODING, cat)
    assert not applies_to_feature(DecisionType.ENCODING, num)
    # imputation needs missingness
    assert not applies_to_feature(DecisionType.IMPUTATION, _numeric_ctx(has_missing=False))
    assert applies_to_feature(DecisionType.IMPUTATION, _numeric_ctx(has_missing=True))


def test_non_applicable_decision_yields_empty_and_non_comparative() -> None:
    # transform on a categorical feature does not apply -> empty A_t -> non-comparative.
    labels = admissible_decisions(DecisionType.TRANSFORM, _categorical_ctx())
    assert labels == ()
    assert not is_comparative(labels)


def test_comparative_when_two_or_more_remain() -> None:
    assert is_comparative(("a", "b"))
    assert not is_comparative(("a",))
    assert not is_comparative(())


def test_registry_returns_data_only_not_a_mutable_view() -> None:
    # admissible_set returns the frozen tuple; mutating a derived list cannot affect it.
    labels = list(admissible_set(DecisionType.OUTLIER))
    labels.append("tampered")
    assert "tampered" not in admissible_set(DecisionType.OUTLIER)
