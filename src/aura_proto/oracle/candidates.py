"""Oracle candidate enumeration (Oracle Design v1 sec.4) — Phase 4A.

The oracle scores a finite, canonical set of candidate decisions ``A_t`` per
instance. That taxonomy is **already frozen** in Phase 2
(:mod:`aura_proto.instances.decisions`); this module is a thin oracle-side
adapter over it — it does **not** redefine ``A_t``. It enumerates the applicable
candidates for an instance, marks the non-comparative case (``|A_t| < 2`` →
failure F4), and packages the result for the oracle workflow.

It returns data only: no decision is applied and nothing is scored here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aura_proto.common.schemas import IndeterminacyReason
from aura_proto.instances.decisions import (
    admissible_decisions,
    admissible_set,
    is_comparative,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import DecisionType
    from aura_proto.instances.decisions import FeatureContext


@dataclass(frozen=True)
class CandidateSet:
    """The candidate decisions the oracle would score for one instance.

    ``comparative`` is ``False`` when applicability filtering leaves fewer than two
    candidates; such instances are non-comparative (Oracle Design v1 sec.4 F4) and
    carry ``indeterminacy_reason = INSUFFICIENT_A_T``.
    """

    decision_type: DecisionType
    feature: str
    canonical: tuple[str, ...]  # the full frozen A_t (before applicability filtering)
    admissible: tuple[str, ...]  # A_t after applicability filtering
    comparative: bool
    indeterminacy_reason: IndeterminacyReason


def enumerate_candidates(
    decision_type: DecisionType, feature: str, ctx: FeatureContext
) -> CandidateSet:
    """Enumerate the oracle's candidate decisions for ``(decision_type, feature)``."""
    admissible = admissible_decisions(decision_type, ctx)
    comparative = is_comparative(admissible)
    reason = IndeterminacyReason.NONE if comparative else IndeterminacyReason.INSUFFICIENT_A_T
    return CandidateSet(
        decision_type=decision_type,
        feature=feature,
        canonical=admissible_set(decision_type),
        admissible=admissible,
        comparative=comparative,
        indeterminacy_reason=reason,
    )


__all__ = ["CandidateSet", "enumerate_candidates"]
