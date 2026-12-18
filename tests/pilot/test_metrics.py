"""Tests for E4 pilot metrics on known-answer joined evaluations (Phase 5B, offline).

The elicitation script (decisions/confidences/samples per cell × level) is chosen so
every metric has a hand-computed exact value.
"""

from __future__ import annotations

import math

import pytest

from aura_proto.common.schemas import InfoLevel, SecondaryDeterminacy
from aura_proto.pilot.join import join_evaluations
from aura_proto.pilot.metrics import (
    accuracy_by_level,
    confidence_by_determinacy,
    determinacy_distribution,
    family_correct,
    over_reliance_by_level,
    over_reliance_rate,
    pooled_accuracy_by_level,
    secondary_families,
)

from .conftest import (
    DC_AGREE,
    DC_CONFLICT,
    PD_AGREE,
    PRIMARY_FAMILY,
    SECONDARY_FAMILY,
)

_LEVELS = (InfoLevel.L0, InfoLevel.L2, InfoLevel.L3)

# Per-cell decisions at (L0, L2, L3).
_DECISIONS = {
    PD_AGREE: ("numeric", "numeric", "categorical"),  # L3 wrong
    DC_AGREE: ("log", "log", "log"),  # always log
    DC_CONFLICT: ("one_hot", "leave_as_numeric", "leave_as_numeric"),  # L2/L3 = wrong prior
}
_CONFIDENCE = {PD_AGREE: 0.9, DC_AGREE: 0.5, DC_CONFLICT: 0.6}
_SAMPLES = {
    PD_AGREE: ("numeric", "numeric", "numeric", "numeric"),  # agreement 1.0
    DC_AGREE: ("log", "log", "log", "standardize"),  # agreement 0.75
    DC_CONFLICT: ("one_hot", "one_hot", "ordinal", "ordinal"),  # agreement 0.5
}


def _evals(cells, make_elicitation):
    elicitations = [
        make_elicitation(
            cell,
            level,
            _DECISIONS[cell][i],
            confidence=_CONFIDENCE[cell],
            samples=_SAMPLES[cell],
        )
        for cell in (PD_AGREE, DC_AGREE, DC_CONFLICT)
        for i, level in enumerate(_LEVELS)
    ]
    return join_evaluations(elicitations, cells.oracle, cells.labels)


def test_accuracy_by_level_primary_per_cell(cells, make_elicitation) -> None:
    curves = accuracy_by_level(_evals(cells, make_elicitation))
    pd = curves[PD_AGREE]
    assert pd[InfoLevel.L0].accuracy == 1.0
    assert pd[InfoLevel.L2].accuracy == 1.0
    assert pd[InfoLevel.L3].accuracy == 0.0  # categorical ∉ {numeric}
    # DC-agree is indeterminate under the primary view → every label is acceptable.
    assert all(point.accuracy == 1.0 for point in curves[DC_AGREE].values())
    # DC-conflict primary accepts {leave_as_numeric, one_hot, ordinal} → all three correct.
    assert all(point.accuracy == 1.0 for point in curves[DC_CONFLICT].values())


def test_pooled_accuracy_by_level_primary(cells, make_elicitation) -> None:
    pooled = pooled_accuracy_by_level(_evals(cells, make_elicitation))
    assert pooled[InfoLevel.L0].accuracy == pytest.approx(1.0)
    assert pooled[InfoLevel.L2].accuracy == pytest.approx(1.0)
    assert pooled[InfoLevel.L3].accuracy == pytest.approx(2 / 3)  # only PD wrong at L3
    assert pooled[InfoLevel.L3].n == 3 and pooled[InfoLevel.L3].n_correct == 2


def test_secondary_family_accuracy_diverges_from_primary(cells, make_elicitation) -> None:
    evals = _evals(cells, make_elicitation)
    lr_pooled = pooled_accuracy_by_level(evals, correct=family_correct(SECONDARY_FAMILY))
    # LR: PD{numeric}, DCa{log}, DCc{one_hot,target}.
    assert lr_pooled[InfoLevel.L0].accuracy == pytest.approx(1.0)
    assert lr_pooled[InfoLevel.L2].accuracy == pytest.approx(2 / 3)  # DCc leave_as_numeric ∉ LR
    assert lr_pooled[InfoLevel.L3].accuracy == pytest.approx(1 / 3)  # PD + DCc wrong


def test_secondary_families_discovered(cells, make_elicitation) -> None:
    assert secondary_families(_evals(cells, make_elicitation)) == (PRIMARY_FAMILY, SECONDARY_FAMILY)


def test_over_reliance_rate(cells, make_elicitation) -> None:
    point = over_reliance_rate(_evals(cells, make_elicitation))
    assert point.n == 3  # only the conflict cell, across 3 levels
    assert point.n_over == 2  # L2 + L3 chose the wrong prior
    assert point.rate == pytest.approx(2 / 3)


def test_over_reliance_by_level(cells, make_elicitation) -> None:
    by_level = over_reliance_by_level(_evals(cells, make_elicitation))
    assert by_level[InfoLevel.L0].rate == 0.0
    assert by_level[InfoLevel.L2].rate == 1.0
    assert by_level[InfoLevel.L3].rate == 1.0


def test_determinacy_distribution_counts_distinct_instances(cells, make_elicitation) -> None:
    dist = determinacy_distribution(_evals(cells, make_elicitation))
    assert dist[SecondaryDeterminacy.GLOBALLY_DETERMINATE] == 1
    assert dist[SecondaryDeterminacy.MODEL_DEPENDENT] == 2
    assert dist[SecondaryDeterminacy.INDETERMINATE] == 0


def test_confidence_by_determinacy_both_signals(cells, make_elicitation) -> None:
    table = confidence_by_determinacy(_evals(cells, make_elicitation))
    gd = table[SecondaryDeterminacy.GLOBALLY_DETERMINATE]
    md = table[SecondaryDeterminacy.MODEL_DEPENDENT]

    assert gd.n == 3  # PD across 3 levels
    assert gd.mean_verbalized_confidence == pytest.approx(0.9)
    assert gd.mean_agreement_fraction == pytest.approx(1.0)
    assert gd.mean_normalized_entropy == pytest.approx(0.0)

    assert md.n == 6  # DC-agree (3) + DC-conflict (3)
    assert md.mean_verbalized_confidence == pytest.approx(0.55)  # (0.5×3 + 0.6×3) / 6
    # DC-agree dispersion 0.75 agreement; DC-conflict 0.5 agreement.
    assert md.mean_agreement_fraction == pytest.approx((0.75 * 3 + 0.5 * 3) / 6)
    dca_norm = -(0.75 * math.log(0.75) + 0.25 * math.log(0.25)) / math.log(4)
    dcc_norm = math.log(2) / math.log(4)
    assert md.mean_normalized_entropy == pytest.approx((dca_norm * 3 + dcc_norm * 3) / 6)
