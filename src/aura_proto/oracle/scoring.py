"""Scoring oracle (Oracle Design v1 sec.1-sec.3; OD-1 D2/D3) — Phase 4B.

Implements the real scoring path on top of the Phase 4A foundations and OD-1:

1. enumerate candidates;
2. score each via the downstream procedure 𝔇 (paired per-seed, per family);
3. compute ``a*`` / acceptable set / determinacy **per family** via the τ band;
4. emit a populated, immutable :class:`~aura_proto.common.schemas.OracleRecord`
   carrying TWO separate views (OD-1 D2):
   - **primary (model-robust):** the primary family (HistGradientBoosting) alone —
     the headline, written to the record's top-level correctness fields;
   - **secondary (heterogeneity):** {HistGB, LR} with a three-way determinacy
     verdict (OD-1 D3), in ``secondary_view`` — never merged into the primary.

This is a **subclass** of the frozen Phase 4A ``Oracle``. The oracle reads no agent
output (independence invariant). Expensive scores are content-addressed/cached.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from aura_proto.common.provenance import code_version
from aura_proto.common.schemas import (
    CandidateScore,
    FamilyResult,
    IndeterminacyReason,
    OracleRecord,
    SecondaryDeterminacy,
    SecondaryView,
)
from aura_proto.oracle.core import Oracle
from aura_proto.oracle.downstream import ScoreBundle, score_candidates
from aura_proto.oracle.tau import compute_acceptable_set

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import InstanceRecord, Provenance
    from aura_proto.datasets.manager import Dataset
    from aura_proto.oracle.cache import OracleCache
    from aura_proto.oracle.config import OracleConfig


def _clean(value: float) -> float | None:
    """Map NaN → None for JSON-safe records."""
    return None if value is None or math.isnan(value) else float(value)


def classify_secondary(primary: FamilyResult, secondary: FamilyResult) -> SecondaryDeterminacy:
    """Three-way determinacy under the secondary view (OD-1 D3).

    - ``indeterminate``: neither family discriminates;
    - ``globally_determinate``: both determinate AND acceptable sets agree;
    - ``model_dependent``: the families diverge — both determinate with differing
      acceptable sets, **or** exactly one family discriminates (e.g. the transform
      cell, indeterminate under trees but determinate under the linear family).

    The "exactly one determinate" edge case is classified ``model_dependent`` per
    OD-1's intent that family divergence is a reported outcome (see
    ``docs/decisions/OD-1_harness.md`` §4 and ``docs/questions.md`` Q-OD-1).
    """
    if not primary.determinate and not secondary.determinate:
        return SecondaryDeterminacy.INDETERMINATE
    if (
        primary.determinate
        and secondary.determinate
        and set(primary.acceptable_set) == set(secondary.acceptable_set)
    ):
        return SecondaryDeterminacy.GLOBALLY_DETERMINATE
    return SecondaryDeterminacy.MODEL_DEPENDENT


class ScoringOracle(Oracle):
    """The Phase 4B / OD-1 oracle: two-view, family-relative correctness via downstream Q + τ."""

    def __init__(
        self,
        config: OracleConfig | None = None,
        *,
        cache: OracleCache | None = None,
    ) -> None:
        super().__init__(config)
        self.cache = cache

    def _scored_bundles(
        self, dataset: Dataset, instance: InstanceRecord, labels: tuple[str, ...]
    ) -> dict[str, ScoreBundle]:
        if self.cache is None:
            return score_candidates(
                dataset, instance.decision_type, instance.feature, labels, config=self.config
            )
        key = self.cache.make_key(
            {
                "dataset_hash": dataset.content_hash,
                "feature": instance.feature,
                "decision_type": instance.decision_type.value,
                "labels": list(labels),
                "config": self.config.fingerprint(),
                "code_version": code_version(),
            }
        )
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        bundles = score_candidates(
            dataset, instance.decision_type, instance.feature, labels, config=self.config
        )
        self.cache.put(key, bundles)
        return bundles

    def _family_result(
        self, family: str, labels: tuple[str, ...], bundles: dict[str, ScoreBundle]
    ) -> FamilyResult:
        per_seed = {label: bundles[label].seeds_for(family) for label in labels}
        tau = compute_acceptable_set(
            per_seed, alpha=self.config.tau.alpha, delta=self.config.tau.delta
        )
        return FamilyResult(
            family=family,
            a_star=tau.a_star,
            acceptable_set=tau.acceptable,
            determinate=tau.determinate,
            indeterminacy_reason=tau.indeterminacy_reason,
        )

    def score_instance(
        self, instance: InstanceRecord, dataset: Dataset, *, provenance: Provenance
    ) -> OracleRecord:
        """Score one instance; emit a two-view, family-relative oracle record (OD-1)."""
        cset = self.candidates_for(instance, dataset)
        base = {
            "provenance": provenance,
            "instance_id": instance.instance_id,
            "dataset_hash": dataset.content_hash,
            "decision_type": instance.decision_type,
            "feature": instance.feature,
            "arm": instance.arm,
        }
        primary_family = self.config.downstream.primary_family
        secondary_family = self.config.downstream.secondary_family

        if not cset.comparative:
            return OracleRecord(
                **base,
                candidates=(),
                determinate=False,
                indeterminacy_reason=IndeterminacyReason.INSUFFICIENT_A_T,
                primary_view=FamilyResult(
                    family=primary_family,
                    determinate=False,
                    indeterminacy_reason=IndeterminacyReason.INSUFFICIENT_A_T,
                ),
                secondary_view=None,
            )

        labels = cset.admissible
        bundles = self._scored_bundles(dataset, instance, labels)

        # Per-family correctness (OD-1 D3). The two views are kept strictly separate.
        primary_result = self._family_result(primary_family, labels, bundles)
        secondary_result = self._family_result(secondary_family, labels, bundles)
        determinacy = classify_secondary(primary_result, secondary_result)

        candidates = tuple(
            CandidateScore(
                label=label,
                q_hat=_clean(bundles[label].q_hat),
                q_var=_clean(bundles[label].q_var),
                per_seed_scores=tuple(
                    s for s in bundles[label].per_seed_scores if not math.isnan(s)
                ),
                per_family_scores=tuple(
                    (fam, score)
                    for fam, score in bundles[label].per_family_scores
                    if not math.isnan(score)
                ),
            )
            for label in labels
        )
        # Flat correctness fields = the PRIMARY view (HistGB alone) — the headline.
        correctness = tuple(
            sorted((label, 1 if label in primary_result.acceptable_set else 0) for label in labels)
        )
        return OracleRecord(
            **base,
            candidates=candidates,
            a_star=primary_result.a_star,
            acceptable_set=primary_result.acceptable_set,
            correctness=correctness,
            determinate=primary_result.determinate,
            indeterminacy_reason=primary_result.indeterminacy_reason,
            primary_view=primary_result,
            secondary_view=SecondaryView(
                families=(primary_result, secondary_result),
                determinacy=determinacy,
            ),
        )


__all__ = ["ScoringOracle", "classify_secondary"]
