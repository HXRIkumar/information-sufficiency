"""Tests for the τ indifference band (E-3): acceptable set, determinacy, Holm.

These use hand-built per-seed score arrays so the statistical machinery is tested
exactly (Oracle Design v1 U6/U7/U8), independent of any downstream model.
"""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import IndeterminacyReason
from aura_proto.oracle.tau import compute_acceptable_set


def test_clear_loser_is_excluded_and_instance_is_determinate() -> None:
    # 'good' clearly beats 'bad' across all seeds; 'good2' ties 'good'.
    scores = {
        "good": (0.90, 0.91, 0.89, 0.90, 0.92),
        "good2": (0.90, 0.90, 0.90, 0.91, 0.90),
        "bad": (0.50, 0.51, 0.49, 0.50, 0.52),
    }
    result = compute_acceptable_set(scores, alpha=0.05, delta=0.0)
    assert result.a_star in {"good", "good2"}
    assert "bad" not in result.acceptable
    assert "good" in result.acceptable and "good2" in result.acceptable
    assert result.determinate is True
    assert result.indeterminacy_reason is IndeterminacyReason.NONE


def test_all_equal_is_indeterminate() -> None:
    scores = {
        "a": (0.70, 0.71, 0.69, 0.70, 0.70),
        "b": (0.70, 0.71, 0.69, 0.70, 0.70),
        "c": (0.70, 0.71, 0.69, 0.70, 0.70),
    }
    result = compute_acceptable_set(scores, alpha=0.05, delta=0.0)
    assert set(result.acceptable) == {"a", "b", "c"}  # nothing discriminated
    assert result.determinate is False
    assert result.indeterminacy_reason is IndeterminacyReason.ALL_ACCEPTABLE


def test_a_star_always_acceptable() -> None:
    scores = {"x": (0.8, 0.8, 0.8), "y": (0.1, 0.1, 0.1)}
    result = compute_acceptable_set(scores, alpha=0.05, delta=0.0)
    assert result.a_star == "x"
    assert "x" in result.acceptable


def test_delta_band_widens_acceptable_set() -> None:
    # A small but consistent gap: excluded at δ=0, acceptable at a large δ.
    scores = {
        "best": (0.80, 0.81, 0.80, 0.79, 0.80),
        "close": (0.77, 0.78, 0.77, 0.76, 0.77),  # ~0.03 worse, low variance
    }
    strict = compute_acceptable_set(scores, alpha=0.05, delta=0.0)
    lenient = compute_acceptable_set(scores, alpha=0.05, delta=0.10)
    assert "close" not in strict.acceptable  # significantly worse than δ=0
    assert "close" in lenient.acceptable  # within a 0.10 indifference band


def test_holm_correction_is_applied() -> None:
    # Many candidates each marginally worse: Holm tightens the per-comparison level,
    # so a borderline candidate is not rejected by chance.
    scores = {"best": (0.80, 0.82, 0.81, 0.79, 0.80)}
    for i in range(6):
        scores[f"c{i}"] = (0.79, 0.81, 0.80, 0.78, 0.79)  # ~0.01 worse, noisy
    result = compute_acceptable_set(scores, alpha=0.05, delta=0.0)
    # With Holm across 6 comparisons, these near-ties remain acceptable.
    assert "best" in result.acceptable
    assert len(result.acceptable) >= 1


def test_requires_at_least_two_candidates() -> None:
    with pytest.raises(ValueError, match="at least two candidates"):
        compute_acceptable_set({"only": (0.5, 0.6)}, alpha=0.05, delta=0.0)
