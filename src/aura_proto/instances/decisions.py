"""Decision-type registry (M-INST taxonomy, Roadmap C1).

The frozen decision taxonomy (Research Decisions v1 Q2; Oracle Design v1 sec.4):
for each :class:`~aura_proto.common.schemas.DecisionType` it exposes the canonical
admissible decision set ``A_t`` (labels only) and the applicability predicates that
filter ``A_t`` for a given feature.

This registry returns **data only**. It never applies a decision, fits anything,
or scores correctness — that is the oracle's job (a later, independent phase).
The canonical sets and parameters are frozen; this module must not add, remove, or
rename decision types or labels.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from aura_proto.common.schemas import DecisionType

# Canonical, parameter-frozen admissible sets per decision type (Oracle Design v1 sec.4).
# Order is significant and must not be edited.
CANONICAL_A_T: dict[DecisionType, tuple[str, ...]] = {
    DecisionType.IMPUTATION: (
        "mean",
        "median",
        "mode",
        "constant_sentinel",
        "model_based",
        "drop_rows",
        "drop_column",
    ),
    DecisionType.ENCODING: (
        "one_hot",
        "ordinal",
        "target",
        "frequency",
        "leave_as_numeric",
    ),
    DecisionType.OUTLIER: (
        "keep",
        "winsorize",
        "remove_rows",
        "transform",
    ),
    DecisionType.TRANSFORM: (
        "none",
        "standardize",
        "min_max",
        "log",
        "power",
        "quantile",
    ),
    DecisionType.TYPE_INFERENCE: (
        "numeric",
        "categorical",
        "datetime",
        "boolean",
        "drop",
    ),
}

ALL_DECISION_TYPES: tuple[DecisionType, ...] = tuple(DecisionType)

_FROZEN = ConfigDict(extra="forbid", frozen=True)


class FeatureContext(BaseModel):
    """The cheap, pre-decision facts an applicability predicate needs about a feature.

    All facts are descriptive (schema + simple data summaries); none encodes
    correctness or any agent/oracle output.
    """

    model_config = _FROZEN

    feature: str
    dtype: str
    is_numeric: bool
    is_categorical: bool
    has_missing: bool = False
    has_target: bool = False
    all_positive: bool | None = None  # numeric only; None when unknown / not numeric


def admissible_set(decision_type: DecisionType) -> tuple[str, ...]:
    """The canonical, unfiltered ``A_t`` for ``decision_type`` (labels only)."""
    return CANONICAL_A_T[decision_type]


def applies_to_feature(decision_type: DecisionType, ctx: FeatureContext) -> bool:
    """Whether ``decision_type`` genuinely applies to the feature (Methodology v1 sec.5).

    - type inference applies to any feature;
    - imputation requires missingness;
    - encoding requires a (logically) categorical feature;
    - outlier handling and numeric transforms require a numeric feature.
    """
    if decision_type is DecisionType.TYPE_INFERENCE:
        return True
    if decision_type is DecisionType.IMPUTATION:
        return ctx.has_missing
    if decision_type is DecisionType.ENCODING:
        return ctx.is_categorical
    if decision_type in (DecisionType.OUTLIER, DecisionType.TRANSFORM):
        return ctx.is_numeric
    return False  # pragma: no cover - exhaustive over the frozen taxonomy


def admissible_decisions(decision_type: DecisionType, ctx: FeatureContext) -> tuple[str, ...]:
    """``A_t`` filtered by applicability for the feature in ``ctx``.

    Returns an empty tuple when the decision type does not apply to the feature.
    Label-level filtering (Oracle Design v1 sec.4):

    - target encoding requires a target column (else ``target`` is excluded);
    - raw ``log`` requires strict positivity (else excluded; the canonical shifted
      variant is an oracle-side parameterization deferred to a later phase).
    """
    if not applies_to_feature(decision_type, ctx):
        return ()
    labels = list(CANONICAL_A_T[decision_type])
    if decision_type is DecisionType.ENCODING and not ctx.has_target:
        labels = [a for a in labels if a != "target"]
    if decision_type is DecisionType.TRANSFORM and ctx.all_positive is not True:
        labels = [a for a in labels if a != "log"]
    return tuple(labels)


def is_comparative(labels: tuple[str, ...]) -> bool:
    """An instance is comparative iff at least two admissible decisions remain.

    ``|A_t| < 2`` after applicability filtering ⇒ non-comparative (Oracle Design
    v1 sec.4 F4): there is nothing to discriminate, so the instance is excluded
    from correctness analysis downstream.
    """
    return len(labels) >= 2


__all__ = [
    "ALL_DECISION_TYPES",
    "CANONICAL_A_T",
    "FeatureContext",
    "admissible_decisions",
    "admissible_set",
    "applies_to_feature",
    "is_comparative",
]
