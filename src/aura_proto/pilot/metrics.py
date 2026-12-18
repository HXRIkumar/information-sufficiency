"""Pilot metrics computation (E4) — Phase 5B pilot plumbing (offline, pure).

Pure calculators over the E3 :class:`~aura_proto.pilot.join.JoinedEvaluation` records
that **compute** the descriptive quantities named in Pilot Spec §12 — they do **not**
interpret them, compare against thresholds, or draw verdicts (that is the gated pilot
analysis, blocked on Q-PILOT-1). The two OD-1 views are reported separately.

Quantities:

- accuracy-by-level curve, per cell and pooled (primary view; secondary per family);
- over-reliance rate in conflict cells (fraction matching the wrong ``a_prior``);
- a confidence-vs-regime table (verbalized confidence + self-consistency dispersion,
  grouped by the three-way determinacy class);
- the three-way determinacy distribution.

This module is measurement-side: it imports no ``oracle``/``labeling`` code.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aura_proto.common.schemas import SecondaryDeterminacy

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import InfoLevel
    from aura_proto.pilot.join import JoinedEvaluation

# A correctness predicate maps a joined evaluation to True/False, or None when the
# notion does not apply to that evaluation (e.g. a family absent from the record);
# None evaluations are excluded from the denominator.
Correctness = Callable[["JoinedEvaluation"], bool | None]


def primary_correct(evaluation: JoinedEvaluation) -> bool:
    """OD-1 primary-view correctness: the agent's decision is in the primary 𝒜*."""
    return evaluation.primary.in_acceptable_set


def family_correct(family: str) -> Correctness:
    """A correctness predicate for one secondary family (``None`` if family absent)."""

    def predicate(evaluation: JoinedEvaluation) -> bool | None:
        if evaluation.secondary is None:
            return None
        for fam in evaluation.secondary.families:
            if fam.family == family:
                return fam.in_acceptable_set
        return None

    return predicate


def secondary_families(evaluations: Iterable[JoinedEvaluation]) -> tuple[str, ...]:
    """The distinct secondary family names present, in first-seen order."""
    seen: list[str] = []
    for evaluation in evaluations:
        if evaluation.secondary is None:
            continue
        for fam in evaluation.secondary.families:
            if fam.family not in seen:
                seen.append(fam.family)
    return tuple(seen)


@dataclass(frozen=True)
class AccuracyPoint:
    """Accuracy at one level: correct count over the applicable count."""

    n: int
    n_correct: int
    accuracy: float | None  # None when n == 0


@dataclass(frozen=True)
class OverReliancePoint:
    """Over-reliance over the conflict-cell evaluations considered."""

    n: int
    n_over: int
    rate: float | None  # None when n == 0


@dataclass(frozen=True)
class ConfidenceRegimeRow:
    """One row of the confidence-vs-regime table (both signals × determinacy class)."""

    determinacy: SecondaryDeterminacy
    n: int
    mean_verbalized_confidence: float | None
    mean_agreement_fraction: float | None
    mean_normalized_entropy: float | None


def _point(flags: list[bool]) -> AccuracyPoint:
    n = len(flags)
    n_correct = sum(1 for flag in flags if flag)
    return AccuracyPoint(n=n, n_correct=n_correct, accuracy=(n_correct / n) if n else None)


def _mean(values: Iterable[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return (sum(present) / len(present)) if present else None


def accuracy_by_level(
    evaluations: Iterable[JoinedEvaluation],
    *,
    correct: Correctness = primary_correct,
) -> dict[str, dict[InfoLevel, AccuracyPoint]]:
    """Accuracy-by-level curve **per cell** (keyed by ``instance_id``).

    ``correct`` selects the view: :func:`primary_correct` (default) for the primary
    view, or :func:`family_correct` for one secondary family. Evaluations where the
    predicate returns ``None`` are excluded.
    """
    cells: dict[str, dict[InfoLevel, list[bool]]] = {}
    for evaluation in evaluations:
        verdict = correct(evaluation)
        if verdict is None:
            continue
        by_level = cells.setdefault(evaluation.instance_id, {})
        by_level.setdefault(evaluation.level, []).append(bool(verdict))
    return {
        cell: {level: _point(flags) for level, flags in by_level.items()}
        for cell, by_level in cells.items()
    }


def pooled_accuracy_by_level(
    evaluations: Iterable[JoinedEvaluation],
    *,
    correct: Correctness = primary_correct,
) -> dict[InfoLevel, AccuracyPoint]:
    """Accuracy-by-level pooled across all cells (one curve)."""
    by_level: dict[InfoLevel, list[bool]] = {}
    for evaluation in evaluations:
        verdict = correct(evaluation)
        if verdict is None:
            continue
        by_level.setdefault(evaluation.level, []).append(bool(verdict))
    return {level: _point(flags) for level, flags in by_level.items()}


def over_reliance_rate(evaluations: Iterable[JoinedEvaluation]) -> OverReliancePoint:
    """Over-reliance rate over all conflict-cell evaluations (``over_reliance`` set)."""
    flags = [e.over_reliance for e in evaluations if e.over_reliance is not None]
    n = len(flags)
    n_over = sum(1 for flag in flags if flag)
    return OverReliancePoint(n=n, n_over=n_over, rate=(n_over / n) if n else None)


def over_reliance_by_level(
    evaluations: Iterable[JoinedEvaluation],
) -> dict[InfoLevel, OverReliancePoint]:
    """Over-reliance rate by level over conflict-cell evaluations."""
    by_level: dict[InfoLevel, list[bool]] = {}
    for evaluation in evaluations:
        if evaluation.over_reliance is None:
            continue
        by_level.setdefault(evaluation.level, []).append(evaluation.over_reliance)
    result: dict[InfoLevel, OverReliancePoint] = {}
    for level, flags in by_level.items():
        n = len(flags)
        n_over = sum(1 for flag in flags if flag)
        result[level] = OverReliancePoint(n=n, n_over=n_over, rate=(n_over / n) if n else None)
    return result


def confidence_by_determinacy(
    evaluations: Iterable[JoinedEvaluation],
) -> dict[SecondaryDeterminacy, ConfidenceRegimeRow]:
    """Confidence-vs-regime table: both signals grouped by three-way determinacy class.

    Only evaluations carrying a secondary determinacy are included. Each row reports
    the mean verbalized confidence and the mean self-consistency dispersion (agreement
    fraction and normalized entropy) for that determinacy class.
    """
    groups: dict[SecondaryDeterminacy, list[JoinedEvaluation]] = {}
    for evaluation in evaluations:
        determinacy = evaluation.determinacy
        if determinacy is None:
            continue
        groups.setdefault(determinacy, []).append(evaluation)
    return {
        determinacy: ConfidenceRegimeRow(
            determinacy=determinacy,
            n=len(members),
            mean_verbalized_confidence=_mean(m.verbalized_confidence for m in members),
            mean_agreement_fraction=_mean(
                m.dispersion.agreement_fraction if m.dispersion.n_parsed else None for m in members
            ),
            mean_normalized_entropy=_mean(
                m.dispersion.normalized_entropy if m.dispersion.n_parsed else None for m in members
            ),
        )
        for determinacy, members in groups.items()
    }


def determinacy_distribution(
    evaluations: Iterable[JoinedEvaluation],
) -> dict[SecondaryDeterminacy, int]:
    """Three-way determinacy distribution over distinct instances (per-instance, not per-level)."""
    per_instance: dict[str, SecondaryDeterminacy] = {}
    for evaluation in evaluations:
        determinacy = evaluation.determinacy
        if determinacy is None or evaluation.instance_id in per_instance:
            continue
        per_instance[evaluation.instance_id] = determinacy
    counts = dict.fromkeys(SecondaryDeterminacy, 0)
    for determinacy in per_instance.values():
        counts[determinacy] += 1
    return counts


__all__ = [
    "AccuracyPoint",
    "ConfidenceRegimeRow",
    "Correctness",
    "OverReliancePoint",
    "accuracy_by_level",
    "confidence_by_determinacy",
    "determinacy_distribution",
    "family_correct",
    "over_reliance_by_level",
    "over_reliance_rate",
    "pooled_accuracy_by_level",
    "primary_correct",
    "secondary_families",
]
