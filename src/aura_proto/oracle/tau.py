"""Statistical indifference band τ (Oracle Design v1 sec.7, Roadmap E-3) — Phase 4B.

τ is not a scalar but an ``(α, δ)``-parameterised, data-derived band over paired
per-seed scores (Research Decisions Q3). For instance ``d``:

1. the empirical best is ``a* = argmax_a Q̂(a; d)``;
2. for each other candidate, the per-seed paired differences ``Δ_s = Q_{a*,s} −
   Q_{a,s}`` are tested one-sided against the minimum meaningful effect ``δ``;
3. a candidate is **acceptable** iff we *cannot* conclude it is worse than ``a*``
   by at least ``δ`` (an equivalence/indifference framing); ``a*`` is always
   acceptable;
4. a **within-instance Holm correction** is applied across the ``|A_t|−1``
   comparisons so the acceptable set is not inflated by chance;
5. ``d`` is **determinate** iff at least one candidate is significantly worse
   (``𝒜* ⊊ A_t``); otherwise indeterminate (``all_acceptable``).

``(α, δ)`` are pilot-set placeholders (see ``OracleConfig.tau`` / questions.md);
the *machinery* here is complete and parameterised by them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from scipy import stats

from aura_proto.common.schemas import IndeterminacyReason


@dataclass(frozen=True)
class TauResult:
    """Outcome of the τ acceptable-set computation for one instance."""

    a_star: str
    acceptable: tuple[str, ...]  # 𝒜*, always includes a_star, sorted
    determinate: bool
    indeterminacy_reason: IndeterminacyReason
    p_values: tuple[tuple[str, float], ...]  # (candidate, Holm-tested p), sorted by label


def _mean(scores: Sequence[float]) -> float:
    arr = np.array(scores, dtype=float)
    valid = arr[~np.isnan(arr)]
    return float(valid.mean()) if valid.size else float("-inf")


def _one_sided_worse_pvalue(diffs: np.ndarray, delta: float) -> float:
    """p-value for H0: mean(Δ) ≤ δ  vs  H1: mean(Δ) > δ (a is worse than a* by ≥ δ)."""
    x = diffs - delta
    if x.size < 2:
        return 1.0  # cannot conclude worse from < 2 paired observations
    if np.allclose(x, x[0]):  # zero variance: decide by the (constant) mean
        return 0.0 if x[0] > 0 else 1.0
    result = stats.ttest_1samp(x, 0.0, alternative="greater")
    p = float(result.pvalue)
    return 1.0 if np.isnan(p) else p


def _holm_rejections(pvalues: Mapping[str, float], alpha: float) -> set[str]:
    """Holm step-down: return the set of candidates rejected (significantly worse)."""
    ordered = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(ordered)
    rejected: set[str] = set()
    for i, (label, p) in enumerate(ordered):
        threshold = alpha / (m - i)
        if p <= threshold:
            rejected.add(label)
        else:
            break  # step-down: once we fail to reject, stop
    return rejected


def compute_acceptable_set(
    per_seed_scores: Mapping[str, Sequence[float]],
    *,
    alpha: float,
    delta: float,
) -> TauResult:
    """Compute ``a*``, the acceptable set, and determinacy from paired per-seed scores.

    ``per_seed_scores`` maps each candidate label to its per-seed Q values (paired
    across labels by seed index).
    """
    labels = list(per_seed_scores)
    if len(labels) < 2:
        raise ValueError("τ requires at least two candidates (non-comparative otherwise)")

    means = {label: _mean(per_seed_scores[label]) for label in labels}
    a_star = max(labels, key=lambda label: (means[label], label))
    star_scores = np.array(per_seed_scores[a_star], dtype=float)

    pvalues: dict[str, float] = {}
    for label in labels:
        if label == a_star:
            continue
        other = np.array(per_seed_scores[label], dtype=float)
        mask = ~(np.isnan(star_scores) | np.isnan(other))
        diffs = star_scores[mask] - other[mask]
        pvalues[label] = _one_sided_worse_pvalue(diffs, delta)

    rejected = _holm_rejections(pvalues, alpha)
    acceptable = tuple(sorted([a_star, *(label for label in pvalues if label not in rejected)]))
    determinate = len(acceptable) < len(labels)
    reason = IndeterminacyReason.NONE if determinate else IndeterminacyReason.ALL_ACCEPTABLE

    return TauResult(
        a_star=a_star,
        acceptable=acceptable,
        determinate=determinate,
        indeterminacy_reason=reason,
        p_values=tuple(sorted(pvalues.items())),
    )


__all__ = ["TauResult", "compute_acceptable_set"]
