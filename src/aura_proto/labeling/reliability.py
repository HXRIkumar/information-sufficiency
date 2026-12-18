"""Inter-rater reliability (Methodology v1 sec.12, Roadmap F2) — Phase 4.

Standard agreement statistics for the double-annotated label subsets: Cohen's κ
(two raters) and Fleiss' κ (n raters). A pre-set reliability floor gates acceptance
of the labeling protocol; below it the protocol is revised, not silently accepted.

Pure, deterministic arithmetic — no external dependency, no research decision.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def cohens_kappa(rater_a: Sequence[Any], rater_b: Sequence[Any]) -> float:
    """Cohen's κ between two raters' label sequences (aligned by item)."""
    if len(rater_a) != len(rater_b):
        raise ValueError("raters must label the same number of items")
    n = len(rater_a)
    if n == 0:
        raise ValueError("need at least one item")
    categories = set(rater_a) | set(rater_b)
    p_observed = sum(1 for x, y in zip(rater_a, rater_b, strict=True) if x == y) / n
    p_a = {c: sum(1 for x in rater_a if x == c) / n for c in categories}
    p_b = {c: sum(1 for y in rater_b if y == c) / n for c in categories}
    p_expected = sum(p_a[c] * p_b[c] for c in categories)
    if p_expected >= 1.0:
        return 1.0
    return (p_observed - p_expected) / (1.0 - p_expected)


def fleiss_kappa(counts: Sequence[Sequence[int]]) -> float:
    """Fleiss' κ from a per-item category-count table (each row sums to n_raters)."""
    if not counts:
        raise ValueError("need at least one item")
    n_items = len(counts)
    n_raters = sum(counts[0])
    if n_raters < 2:
        raise ValueError("Fleiss' κ requires at least 2 raters")
    if any(sum(row) != n_raters for row in counts):
        raise ValueError("every item must have the same number of raters")

    n_categories = len(counts[0])
    totals = [sum(counts[i][j] for i in range(n_items)) for j in range(n_categories)]
    p_j = [t / (n_items * n_raters) for t in totals]
    p_e = sum(p**2 for p in p_j)

    p_i = [
        (sum(counts[i][j] ** 2 for j in range(n_categories)) - n_raters)
        / (n_raters * (n_raters - 1))
        for i in range(n_items)
    ]
    p_bar = sum(p_i) / n_items
    if p_e >= 1.0:
        return 1.0
    return (p_bar - p_e) / (1.0 - p_e)


def meets_floor(kappa: float, floor: float) -> bool:
    """Whether an agreement statistic meets the pre-set reliability floor."""
    return kappa >= floor


__all__ = ["cohens_kappa", "fleiss_kappa", "meets_floor"]
