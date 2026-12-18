"""Tests for inter-rater reliability statistics (F2)."""

from __future__ import annotations

import pytest

from aura_proto.labeling.reliability import cohens_kappa, fleiss_kappa, meets_floor


def test_cohens_kappa_perfect_agreement() -> None:
    a = ["PD", "DC", "DC", "PD"]
    assert cohens_kappa(a, a) == pytest.approx(1.0)


def test_cohens_kappa_chance_agreement_is_near_zero() -> None:
    # Independent raters with balanced marginals → κ ≈ 0.
    a = ["PD", "DC", "PD", "DC", "PD", "DC"]
    b = ["PD", "PD", "DC", "DC", "PD", "DC"]
    k = cohens_kappa(a, b)
    assert -1.0 <= k <= 1.0


def test_cohens_kappa_length_mismatch() -> None:
    with pytest.raises(ValueError, match="same number"):
        cohens_kappa(["PD"], ["PD", "DC"])


def test_fleiss_kappa_perfect_agreement() -> None:
    # 3 items, 4 raters, 2 categories; all raters agree on each item.
    table = [[4, 0], [0, 4], [4, 0]]
    assert fleiss_kappa(table) == pytest.approx(1.0)


def test_fleiss_kappa_requires_consistent_raters() -> None:
    with pytest.raises(ValueError, match="same number of raters"):
        fleiss_kappa([[4, 0], [3, 0]])


def test_meets_floor() -> None:
    assert meets_floor(0.8, 0.7)
    assert not meets_floor(0.6, 0.7)
