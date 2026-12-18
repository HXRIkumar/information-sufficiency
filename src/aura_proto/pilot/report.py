"""Serialize the E4 pilot metrics to a stable, JSON-able summary — Phase 5B.

A pure serializer over the E3 joined evaluations: it runs the E4 calculators and
flattens them into a plain dict (enums → their ``.value``) so a pilot run's descriptive
output can be persisted/compared reproducibly. It applies **no** thresholds and draws
**no** verdicts — the two OD-1 views are reported separately.

Measurement-side and guard-safe: imports only :mod:`aura_proto.pilot.metrics` (and the
join types for typing) — never ``oracle``/``labeling``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aura_proto.pilot.metrics import (
    confidence_by_determinacy,
    determinacy_distribution,
    family_correct,
    over_reliance_by_level,
    over_reliance_rate,
    pooled_accuracy_by_level,
    secondary_families,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Iterable

    from aura_proto.pilot.join import JoinedEvaluation
    from aura_proto.pilot.metrics import AccuracyPoint, OverReliancePoint


def _acc(point: AccuracyPoint) -> dict:
    return {"n": point.n, "n_correct": point.n_correct, "accuracy": point.accuracy}


def _over(point: OverReliancePoint) -> dict:
    return {"n": point.n, "n_over": point.n_over, "rate": point.rate}


def summarize(joined: Iterable[JoinedEvaluation]) -> dict:
    """Flatten the E4 descriptive metrics for one joined evaluation set into a JSON-able dict."""
    evaluations = list(joined)
    families = list(secondary_families(evaluations))
    return {
        "n_joined": len(evaluations),
        "determinacy_distribution": {
            k.value: v for k, v in determinacy_distribution(evaluations).items()
        },
        "secondary_families": families,
        "accuracy_by_level_primary": {
            level.value: _acc(point)
            for level, point in pooled_accuracy_by_level(evaluations).items()
        },
        "accuracy_by_level_secondary": {
            family: {
                level.value: _acc(point)
                for level, point in pooled_accuracy_by_level(
                    evaluations, correct=family_correct(family)
                ).items()
            }
            for family in families
        },
        "over_reliance": _over(over_reliance_rate(evaluations)),
        "over_reliance_by_level": {
            level.value: _over(point)
            for level, point in over_reliance_by_level(evaluations).items()
        },
        "confidence_by_determinacy": {
            row.determinacy.value: {
                "n": row.n,
                "mean_verbalized_confidence": row.mean_verbalized_confidence,
                "mean_agreement_fraction": row.mean_agreement_fraction,
                "mean_normalized_entropy": row.mean_normalized_entropy,
            }
            for row in confidence_by_determinacy(evaluations).values()
        },
    }


__all__ = ["summarize"]
