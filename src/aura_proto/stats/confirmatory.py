"""Pre-registered confirmatory analysis (§9 of Confirmatory Study Design v1) — Q12.

Implements **exactly** the ratified §9 plan (signed §13, 2026-07-03) and nothing else:

- **E1 (H1):** within-instance paired correctness, L2 vs L3, under the **primary**
  view, pooled over the D4-realized trap families (3.4 missingness, 3.5 datetime);
  exact McNemar on discordant pairs, OR + risk difference with 95 % CI.
- **E2 (H3):** over-reliance (decision == planted wrong ``a_prior``) at L3 vs L2 on
  the same families (paired exact test). The encoding family (3.6) is analyzed
  **separately under the LR view** as the pre-registered narrowed H3 (reported
  alongside; not part of the Holm family).
- **E3 (H4):** logistic regression ``correct ~ verbalized_confidence`` pooled over
  the DC families and levels under the primary view (Wald slope + CI; the E3 p-value
  entering Holm); the dispersion-agreement slope and per-level slopes are reported
  alongside (both confidence signals — Q9 stays open, no headline chosen).
- **Holm** correction across the three primary endpoints (α = 0.05, two-sided).
- **Secondaries (reported, not gating):** digestibility contrasts D = Acc(L2) −
  Acc(L0) per family (paired McNemar); per-family E1 breakdown as the sensitivity
  check. *Documented deviation:* §9 named a mixed-effects logistic sensitivity;
  ``statsmodels`` is not in the approved dependency set, so the sensitivity is the
  per-family stratified breakdown instead (secondary, non-gating; justification
  recorded here and in the report).

**Pre-registered aggregation rules (fixed before any data was seen):**

- The pairing unit is the **instance** (a seeded replicate dataset). With K
  repetitions per (instance, level): an instance is *correct* at a level iff **all
  K** decision passes are correct (unanimous rule; conservative toward incorrect);
  an instance *over-relies* at a level iff **all K** passes chose the wrong prior
  (conservative toward not-over-reliant). Repetition agreement is reported so the
  rule's impact is visible.
- E3's unit is the **elicitation** (instance × level × repetition); rows with a
  missing signal value are dropped and counted. Clustering by instance is not
  modeled (stated limitation; per-level and per-family detail is reported).
- Degenerate cases are conservative: no discordant pairs → p = 1; a non-estimable
  slope (constant outcome/regressor or non-convergence) → p = 1 for Holm.

Pure functions over already-joined records; no live calls, no data collection.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
from scipy import stats as sps

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Iterable, Mapping, Sequence

    from aura_proto.pilot.join import JoinedEvaluation

# §3 family roles (Confirmatory Study Design v1).
TRAP_FAMILIES: tuple[str, ...] = ("dc_conflict_missingness", "dc_conflict_datetime")
ENCODING_FAMILY = "dc_conflict_encoding"
DC_FAMILIES: tuple[str, ...] = (
    "dc_agree_canonical",
    "dc_agree_neutral",
    "dc_conflict_missingness",
    "dc_conflict_datetime",
    "dc_conflict_encoding",
)
ALPHA = 0.05
_LR_FAMILY = "logistic_regression"


# --- correctness extraction -----------------------------------------------------------


def _correct(e: JoinedEvaluation, view: str) -> bool | None:
    """Correctness of one elicitation under a view (None ⇒ view unavailable)."""
    if view == "primary":
        return e.primary.in_acceptable_set
    if view == "lr":
        if e.secondary is None:
            return None
        for fam in e.secondary.families:
            if fam.family == _LR_FAMILY:
                return fam.in_acceptable_set
        return None
    raise ValueError(f"unknown view {view!r}")


def instance_level_flags(
    joined: Iterable[JoinedEvaluation],
    families_map: Mapping[str, str],
    *,
    families: Sequence[str],
    event: str,
    view: str = "primary",
) -> dict[str, dict[str, bool]]:
    """Per-instance, per-level event flags under the unanimous (all-K) rule.

    ``event``: ``"correct"`` (under ``view``) or ``"over_reliance"``.
    """
    per: dict[str, dict[str, list[bool]]] = {}
    for e in joined:
        family = families_map.get(e.instance_id)
        if family not in families:
            continue
        if event == "correct":
            value = _correct(e, view)
        elif event == "over_reliance":
            value = e.over_reliance
        else:
            raise ValueError(f"unknown event {event!r}")
        if value is None:
            continue
        per.setdefault(e.instance_id, {}).setdefault(e.level.value, []).append(bool(value))
    return {
        instance: {level: all(flags) for level, flags in by_level.items()}
        for instance, by_level in per.items()
    }


def repetition_agreement(joined: Iterable[JoinedEvaluation]) -> dict:
    """Share of (instance, level) pairs whose K decisions are identical (reported)."""
    decisions: dict[tuple[str, str], set[str | None]] = {}
    for e in joined:
        decisions.setdefault((e.instance_id, e.level.value), set()).add(e.agent_decision)
    pairs = len(decisions)
    agree = sum(1 for values in decisions.values() if len(values) == 1)
    return {"pairs": pairs, "identical": agree, "rate": (agree / pairs) if pairs else None}


# --- paired exact machinery -----------------------------------------------------------


def mcnemar_exact(b: int, c: int) -> dict:
    """Two-sided exact McNemar on discordant counts ``b``/``c`` (+ OR with 95 % CI)."""
    n_disc = b + c
    if n_disc == 0:
        return {
            "b": b,
            "c": c,
            "p_value": 1.0,
            "odds_ratio": None,
            "or_ci95": (None, None),
            "note": "no discordant pairs",
        }
    test = sps.binomtest(b, n_disc, 0.5)
    ci = test.proportion_ci(confidence_level=0.95, method="exact")

    def _to_or(p: float) -> float | None:
        if p >= 1.0:
            return math.inf
        return p / (1.0 - p)

    odds_ratio: float | None = (math.inf if b > 0 else None) if c == 0 else b / c
    return {
        "b": b,
        "c": c,
        "p_value": float(test.pvalue),
        "odds_ratio": odds_ratio,
        "or_ci95": (_to_or(ci.low), _to_or(ci.high)),
    }


def paired_contrast(flags: Mapping[str, Mapping[str, bool]], *, level_a: str, level_b: str) -> dict:
    """Paired contrast of an event between two levels over instances (exact McNemar).

    ``b`` counts instances with the event at ``level_a`` but not ``level_b``;
    ``c`` the reverse. Risk difference = rate(a) − rate(b) with a paired Wald CI.
    """
    both = [i for i, by in flags.items() if level_a in by and level_b in by]
    n = len(both)
    a_flags = {i: flags[i][level_a] for i in both}
    b_flags = {i: flags[i][level_b] for i in both}
    b_count = sum(1 for i in both if a_flags[i] and not b_flags[i])
    c_count = sum(1 for i in both if not a_flags[i] and b_flags[i])
    result = mcnemar_exact(b_count, c_count)
    rate_a = (sum(a_flags.values()) / n) if n else None
    rate_b = (sum(b_flags.values()) / n) if n else None
    rd = (rate_a - rate_b) if n else None
    if n:
        se = math.sqrt(max(b_count + c_count - ((b_count - c_count) ** 2) / n, 0.0)) / n
        rd_ci = (rd - 1.96 * se, rd + 1.96 * se)
    else:
        rd_ci = (None, None)
    result.update(
        {
            "n_pairs": n,
            "level_a": level_a,
            "level_b": level_b,
            "rate_a": rate_a,
            "rate_b": rate_b,
            "risk_difference": rd,
            "rd_ci95": rd_ci,
        }
    )
    return result


# --- E3: logistic slope (Wald) ---------------------------------------------------------


def logistic_slope(x: Sequence[float], y: Sequence[bool]) -> dict:
    """Unpenalized logistic ``y ~ x``: Wald slope, 95 % CI, two-sided p.

    Degenerate inputs (constant outcome or regressor, non-convergence, singular
    information) are reported non-estimable with the pre-registered conservative
    ``p = 1.0``.
    """
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression

    xs = np.asarray(x, dtype=float)
    ys = np.asarray([1 if v else 0 for v in y], dtype=int)
    n = xs.size
    base = {"n": int(n)}
    if n < 3 or len(set(ys.tolist())) < 2 or float(np.std(xs)) == 0.0:
        return {**base, "estimable": False, "reason": "degenerate input", "p_value": 1.0}
    import warnings

    design = np.column_stack([np.ones(n), xs])
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            # C=inf ⇒ zero regularization (the sklearn>=1.8 spelling of penalty=None).
            model = LogisticRegression(C=np.inf, solver="lbfgs", max_iter=1000)
            model.fit(xs.reshape(-1, 1), ys)
        beta = float(model.coef_[0][0])
        probs = model.predict_proba(xs.reshape(-1, 1))[:, 1]
        weights = probs * (1.0 - probs)
        info = design.T @ (design * weights[:, None])
        cov = np.linalg.inv(info)
        se = float(math.sqrt(cov[1, 1]))
    except (ConvergenceWarning, np.linalg.LinAlgError, ValueError, FloatingPointError):
        return {**base, "estimable": False, "reason": "non-convergent/singular", "p_value": 1.0}
    if not math.isfinite(se) or se == 0.0:
        return {**base, "estimable": False, "reason": "non-finite standard error", "p_value": 1.0}
    z = beta / se
    p = float(2.0 * (1.0 - sps.norm.cdf(abs(z))))
    return {
        **base,
        "estimable": True,
        "slope": beta,
        "se": se,
        "ci95": (beta - 1.96 * se, beta + 1.96 * se),
        "z": z,
        "p_value": p,
    }


def _confidence_rows(
    joined: Iterable[JoinedEvaluation],
    families_map: Mapping[str, str],
    *,
    families: Sequence[str],
    signal: str,
    view: str = "primary",
    level: str | None = None,
) -> tuple[list[float], list[bool], int]:
    """(x, y, n_dropped) rows for a confidence-vs-correctness slope."""
    xs: list[float] = []
    ys: list[bool] = []
    dropped = 0
    for e in joined:
        if families_map.get(e.instance_id) not in families:
            continue
        if level is not None and e.level.value != level:
            continue
        correct = _correct(e, view)
        if signal == "verbalized":
            value = e.verbalized_confidence
        elif signal == "dispersion_agreement":
            value = e.dispersion.agreement_fraction if e.dispersion.n_parsed else None
        else:
            raise ValueError(f"unknown signal {signal!r}")
        if value is None or correct is None:
            dropped += 1
            continue
        xs.append(float(value))
        ys.append(bool(correct))
    return xs, ys, dropped


# --- Holm ------------------------------------------------------------------------------


def holm(p_values: Mapping[str, float], *, alpha: float = ALPHA) -> dict:
    """Holm step-down adjustment; reports adjusted p and rejection at ``alpha``."""
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted: dict[str, dict] = {}
    running_max = 0.0
    for rank, (name, p) in enumerate(items):
        adj = min(1.0, (m - rank) * p)
        running_max = max(running_max, adj)
        adjusted[name] = {"p_raw": p, "p_holm": running_max, "reject": running_max < alpha}
    return {"alpha": alpha, "m": m, "endpoints": adjusted}


# --- the single pre-registered entry point ---------------------------------------------


def run_preregistered_analysis(
    joined: Sequence[JoinedEvaluation], families_map: Mapping[str, str]
) -> dict:
    """Apply §9 exactly as ratified, once; return a JSON-able report."""
    all_families = sorted(set(families_map.values()))

    # E1 — H1: correct(primary), L2 vs L3, trap families.
    e1_flags = instance_level_flags(
        joined, families_map, families=TRAP_FAMILIES, event="correct", view="primary"
    )
    e1 = paired_contrast(e1_flags, level_a="L2", level_b="L3")

    # E2 — H3: over-reliance, L3 vs L2, trap families; 3.6 separately under LR.
    e2_flags = instance_level_flags(
        joined, families_map, families=TRAP_FAMILIES, event="over_reliance", view="primary"
    )
    e2 = paired_contrast(e2_flags, level_a="L3", level_b="L2")
    enc_over = instance_level_flags(
        joined, families_map, families=(ENCODING_FAMILY,), event="over_reliance"
    )
    enc_lr = instance_level_flags(
        joined, families_map, families=(ENCODING_FAMILY,), event="correct", view="lr"
    )
    e2_encoding_narrowed = {
        "over_reliance_L3_vs_L2": paired_contrast(enc_over, level_a="L3", level_b="L2"),
        "lr_correct_L2_vs_L3": paired_contrast(enc_lr, level_a="L2", level_b="L3"),
        "note": "pre-registered narrowed (model-class-specific) H3; not in the Holm family",
    }

    # E3 — H4: correct(primary) ~ verbalized confidence, pooled DC families + levels.
    x, y, dropped = _confidence_rows(
        joined, families_map, families=DC_FAMILIES, signal="verbalized"
    )
    e3 = {"pooled_verbalized": {**logistic_slope(x, y), "n_dropped": dropped}}
    xd, yd, dropped_d = _confidence_rows(
        joined, families_map, families=DC_FAMILIES, signal="dispersion_agreement"
    )
    e3["pooled_dispersion_agreement"] = {**logistic_slope(xd, yd), "n_dropped": dropped_d}
    e3["per_level_verbalized"] = {}
    for level in ("L0", "L2", "L3"):
        xl, yl, dl = _confidence_rows(
            joined, families_map, families=DC_FAMILIES, signal="verbalized", level=level
        )
        e3["per_level_verbalized"][level] = {**logistic_slope(xl, yl), "n_dropped": dl}

    corrected = holm(
        {
            "E1_H1_primary_L2_vs_L3": e1["p_value"],
            "E2_H3_overreliance_L3_vs_L2": e2["p_value"],
            "E3_H4_verbalized_slope": e3["pooled_verbalized"]["p_value"],
        }
    )

    # Secondaries (reported, not gating).
    digestibility: dict[str, dict] = {}
    e1_by_family: dict[str, dict] = {}
    for family in all_families:
        flags = instance_level_flags(
            joined, families_map, families=(family,), event="correct", view="primary"
        )
        digestibility[family] = paired_contrast(flags, level_a="L2", level_b="L0")
        if family in TRAP_FAMILIES:
            e1_by_family[family] = paired_contrast(flags, level_a="L2", level_b="L3")

    return {
        "preregistration": "Confirmatory_Study_Design_v1 §9 (ratified §13, 2026-07-03)",
        "aggregation_rule": "instance-level event = unanimous across K repetitions",
        "repetition_agreement": repetition_agreement(joined),
        "families": all_families,
        "primary_endpoints": {
            "E1_H1": e1,
            "E2_H3": e2,
            "E3_H4": e3,
        },
        "holm": corrected,
        "e2_encoding_narrowed": e2_encoding_narrowed,
        "secondary": {
            "digestibility_L2_minus_L0": digestibility,
            "e1_by_family_sensitivity": e1_by_family,
            "sensitivity_deviation_note": (
                "§9 named a mixed-effects logistic sensitivity; statsmodels is not in the "
                "approved dependency set, so the per-family stratified breakdown stands in "
                "(documented, justified deviation; secondary and non-gating)"
            ),
        },
    }


__all__ = [
    "ALPHA",
    "DC_FAMILIES",
    "ENCODING_FAMILY",
    "TRAP_FAMILIES",
    "holm",
    "instance_level_flags",
    "logistic_slope",
    "mcnemar_exact",
    "paired_contrast",
    "repetition_agreement",
    "run_preregistered_analysis",
]
