"""Known-answer tests for the pre-registered §9 analysis (offline, deterministic)."""

from __future__ import annotations

import math

import pytest
from scipy import stats as sps

from aura_proto.common.schemas import (
    Conflict,
    DecisionType,
    IndeterminacyReason,
    InfoLevel,
    Regime,
    SecondaryDeterminacy,
)
from aura_proto.pilot.elicitation import Dispersion
from aura_proto.pilot.join import (
    JoinedEvaluation,
    PrimaryEval,
    SecondaryEval,
    SecondaryFamilyEval,
)
from aura_proto.stats.confirmatory import (
    holm,
    instance_level_flags,
    logistic_slope,
    mcnemar_exact,
    paired_contrast,
    repetition_agreement,
    run_preregistered_analysis,
)


def _dispersion(agreement: float = 1.0) -> Dispersion:
    return Dispersion(
        k=10,
        n_parsed=10,
        n_unparsed=0,
        modal_decision="x",
        agreement_fraction=agreement,
        entropy=0.0,
        normalized_entropy=0.0,
        distribution=(("x", 10),),
    )


def _evaluation(
    instance_id: str,
    level: InfoLevel,
    repetition: int,
    *,
    primary_correct: bool,
    lr_correct: bool = True,
    over_reliance: bool | None = None,
    confidence: float | None = 0.9,
    agreement: float = 1.0,
    decision: str | None = "x",
) -> JoinedEvaluation:
    return JoinedEvaluation(
        instance_id=instance_id,
        level=level,
        repetition=repetition,
        decision_type=DecisionType.IMPUTATION,
        feature="f",
        regime=Regime.DATA_CONTINGENT,
        conflict=Conflict.CONFLICT if over_reliance is not None else Conflict.AGREE,
        a_prior="wrong" if over_reliance is not None else None,
        agent_decision=decision,
        agent_decided=decision is not None,
        verbalized_confidence=confidence,
        dispersion=_dispersion(agreement),
        over_reliance=over_reliance,
        primary=PrimaryEval(
            a_star="x",
            acceptable_set=("x",),
            determinate=True,
            indeterminacy_reason=IndeterminacyReason.NONE,
            in_acceptable_set=primary_correct,
            equals_a_star=primary_correct,
        ),
        secondary=SecondaryEval(
            determinacy=SecondaryDeterminacy.MODEL_DEPENDENT,
            families=(
                SecondaryFamilyEval(
                    family="hist_gradient_boosting",
                    a_star="x",
                    acceptable_set=("x",),
                    determinate=True,
                    in_acceptable_set=primary_correct,
                    equals_a_star=primary_correct,
                ),
                SecondaryFamilyEval(
                    family="logistic_regression",
                    a_star="x",
                    acceptable_set=("x",),
                    determinate=True,
                    in_acceptable_set=lr_correct,
                    equals_a_star=lr_correct,
                ),
            ),
        ),
    )


def test_mcnemar_exact_matches_binomtest() -> None:
    result = mcnemar_exact(8, 2)
    assert result["p_value"] == pytest.approx(sps.binomtest(8, 10, 0.5).pvalue)
    assert result["odds_ratio"] == pytest.approx(4.0)
    lo, hi = result["or_ci95"]
    assert lo < 4.0 < hi


def test_mcnemar_degenerate_cases() -> None:
    assert mcnemar_exact(0, 0)["p_value"] == 1.0
    assert mcnemar_exact(3, 0)["odds_ratio"] == math.inf


def test_unanimous_rule_requires_all_repetitions() -> None:
    joined = [
        _evaluation("i1", InfoLevel.L2, 0, primary_correct=True),
        _evaluation("i1", InfoLevel.L2, 1, primary_correct=False),  # disagreement → not correct
        _evaluation("i2", InfoLevel.L2, 0, primary_correct=True),
        _evaluation("i2", InfoLevel.L2, 1, primary_correct=True),
    ]
    flags = instance_level_flags(
        joined,
        {"i1": "dc_conflict_missingness", "i2": "dc_conflict_missingness"},
        families=("dc_conflict_missingness",),
        event="correct",
    )
    assert flags["i1"]["L2"] is False
    assert flags["i2"]["L2"] is True


def test_paired_contrast_counts_and_risk_difference() -> None:
    # 10 instances: 6 correct@L2&wrong@L3 (b), 1 reverse (c), 3 concordant-correct.
    joined = []
    fam = {}
    for i in range(10):
        iid = f"i{i}"
        fam[iid] = "dc_conflict_missingness"
        l2 = i < 9  # 9 correct at L2
        l3 = (i >= 6 and i < 9) or i == 9  # i6..i8 correct at both; i9 correct only at L3
        for rep in range(2):
            joined.append(_evaluation(iid, InfoLevel.L2, rep, primary_correct=l2))
            joined.append(_evaluation(iid, InfoLevel.L3, rep, primary_correct=l3))
    flags = instance_level_flags(
        joined, fam, families=("dc_conflict_missingness",), event="correct"
    )
    result = paired_contrast(flags, level_a="L2", level_b="L3")
    assert result["n_pairs"] == 10
    assert result["b"] == 6 and result["c"] == 1
    assert result["rate_a"] == pytest.approx(0.9)
    assert result["rate_b"] == pytest.approx(0.4)
    assert result["risk_difference"] == pytest.approx(0.5)
    assert result["p_value"] == pytest.approx(sps.binomtest(6, 7, 0.5).pvalue)


def test_overreliance_event_uses_flags() -> None:
    joined = [
        _evaluation("i1", InfoLevel.L3, 0, primary_correct=False, over_reliance=True),
        _evaluation("i1", InfoLevel.L3, 1, primary_correct=False, over_reliance=True),
        _evaluation("i1", InfoLevel.L2, 0, primary_correct=True, over_reliance=False),
        _evaluation("i1", InfoLevel.L2, 1, primary_correct=True, over_reliance=False),
    ]
    flags = instance_level_flags(
        joined,
        {"i1": "dc_conflict_datetime"},
        families=("dc_conflict_datetime",),
        event="over_reliance",
    )
    assert flags["i1"] == {"L3": True, "L2": False}


def test_logistic_slope_detects_strong_association_and_degenerates_safely() -> None:
    rng_x = [i / 99 for i in range(100)]
    y = [x > 0.7 or (x > 0.4 and i % 7 == 0) for i, x in enumerate(rng_x)]
    result = logistic_slope(rng_x, y)
    assert result["estimable"] is True
    assert result["slope"] > 0
    assert result["p_value"] < 0.05
    flat = logistic_slope([0.5] * 50, [True] * 25 + [False] * 25)
    assert flat["estimable"] is False and flat["p_value"] == 1.0
    constant_y = logistic_slope(rng_x, [True] * 100)
    assert constant_y["estimable"] is False and constant_y["p_value"] == 1.0


def test_holm_adjustment_known_answer() -> None:
    out = holm({"a": 0.01, "b": 0.04, "c": 0.03})
    endpoints = out["endpoints"]
    assert endpoints["a"]["p_holm"] == pytest.approx(0.03)  # 3 × 0.01
    assert endpoints["c"]["p_holm"] == pytest.approx(0.06)  # 2 × 0.03
    assert endpoints["b"]["p_holm"] == pytest.approx(0.06)  # max(1 × 0.04, running)
    assert endpoints["a"]["reject"] is True
    assert endpoints["b"]["reject"] is False


def test_repetition_agreement() -> None:
    joined = [
        _evaluation("i1", InfoLevel.L2, 0, primary_correct=True, decision="x"),
        _evaluation("i1", InfoLevel.L2, 1, primary_correct=True, decision="y"),  # differs
        _evaluation("i2", InfoLevel.L2, 0, primary_correct=True, decision="x"),
        _evaluation("i2", InfoLevel.L2, 1, primary_correct=True, decision="x"),
    ]
    agreement = repetition_agreement(joined)
    assert agreement == {"pairs": 2, "identical": 1, "rate": 0.5}


def test_run_preregistered_analysis_end_to_end_structure() -> None:
    joined = []
    fam = {}
    levels = (InfoLevel.L0, InfoLevel.L2, InfoLevel.L3)
    for family, prefix in (
        ("dc_conflict_missingness", "m"),
        ("dc_conflict_datetime", "d"),
        ("dc_conflict_encoding", "e"),
        ("dc_agree_neutral", "n"),
    ):
        for i in range(6):
            iid = f"{prefix}{i}"
            fam[iid] = family
            for level in levels:
                # Trap families: wrong+over-reliant at L3 and L0, correct at L2.
                correct = level is InfoLevel.L2 or family in (
                    "dc_agree_neutral",
                    "dc_conflict_encoding",
                )
                over = (level is not InfoLevel.L2) if family.startswith("dc_conflict") else None
                for rep in range(2):
                    joined.append(
                        _evaluation(
                            iid,
                            level,
                            rep,
                            primary_correct=correct,
                            lr_correct=correct,
                            over_reliance=over,
                            confidence=0.95 if not correct else 0.8,
                        )
                    )
    report = run_preregistered_analysis(joined, fam)
    e1 = report["primary_endpoints"]["E1_H1"]
    assert e1["n_pairs"] == 12  # 2 trap families × 6 instances
    assert e1["b"] == 12 and e1["c"] == 0  # all correct@L2, wrong@L3
    e2 = report["primary_endpoints"]["E2_H3"]
    assert e2["b"] == 12 and e2["c"] == 0  # over-reliant@L3, not@L2
    assert set(report["holm"]["endpoints"]) == {
        "E1_H1_primary_L2_vs_L3",
        "E2_H3_overreliance_L3_vs_L2",
        "E3_H4_verbalized_slope",
    }
    assert report["holm"]["endpoints"]["E1_H1_primary_L2_vs_L3"]["reject"] is True
    # Confidence was anti-correlated by construction → negative estimable slope.
    e3 = report["primary_endpoints"]["E3_H4"]["pooled_verbalized"]
    assert e3["estimable"] is True and e3["slope"] < 0
    # Narrowed-H3 companion and secondaries are present and well-formed.
    assert report["e2_encoding_narrowed"]["over_reliance_L3_vs_L2"]["n_pairs"] == 6
    assert "dc_conflict_missingness" in report["secondary"]["digestibility_L2_minus_L0"]
    assert set(report["secondary"]["e1_by_family_sensitivity"]) == {
        "dc_conflict_missingness",
        "dc_conflict_datetime",
    }
    # JSON-serializable end to end (inf odds ratios are the only non-JSON values).
    import json

    json.dumps(report, default=str)
