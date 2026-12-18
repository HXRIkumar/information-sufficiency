"""Downstream procedure 𝔇 (Oracle Design v1 sec.5; OD-1 D1) — Phase 4B.

Produces the quality functional ``Q``: the held-out downstream performance of
applying a candidate decision within the reference pipeline. The protocol is
leakage-safe (every transform fits on the train fold only, via the assembler) and
deterministic (fixed estimator/seed and fixed fold partitions per seed).

- **Correctness-defining families** (OD-1 D1, heterogeneous nonlinear + linear):
  primary **HistGradientBoosting**, secondary **L2-regularized LogisticRegression**
  run inside the fixed OD-1 harness (`docs/decisions/OD-1_harness.md`). RandomForest
  is **not** correctness-defining; it may be enabled only as an optional, separately
  reported robustness probe that never feeds ``a*``.
- **Metric:** both families' correctness uses the **primary metric (balanced
  accuracy)** so model-dependence (OD-1 D3) is not confounded with metric choice;
  macro-F1 is the declared secondary metric (sensitivity, not gating).
- **Estimation:** repeated stratified k-fold with ``S`` seeds; the same fold
  partitions are reused across all candidates *and families* within a seed, so
  per-seed scores are paired for the τ test (Oracle Design v1 sec.7).

Nothing here selects ``a*`` or computes the τ band — that is E-3/E-4.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning, UndefinedMetricWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold

from aura_proto.oracle.interfaces import DownstreamProcedure
from aura_proto.oracle.leakage import Fold
from aura_proto.oracle.pipeline import FoldMatrices, PipelineError, assemble_fold

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import DecisionType
    from aura_proto.datasets.manager import Dataset
    from aura_proto.oracle.config import OracleConfig


@dataclass(frozen=True)
class DownstreamSpec:
    """A (family, metric) pair: how to build the estimator and score predictions."""

    family: str
    metric_name: str
    model_factory: Callable[[int], object]
    metric_fn: Callable[[np.ndarray, np.ndarray], float]


def _hist_gb(seed: int) -> object:
    return HistGradientBoostingClassifier(random_state=seed)


def _logistic_regression(seed: int) -> object:
    # L2-regularized LR (L2 is scikit-learn's default penalty) in the OD-1 harness:
    # the reference pipeline scales/encodes the non-test columns; the studied-feature
    # block is the candidate's output, untouched by the harness.
    return LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000, random_state=seed)


def _random_forest(seed: int) -> object:
    return RandomForestClassifier(n_estimators=100, random_state=seed, n_jobs=1)


def _balanced_accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(balanced_accuracy_score(y_true, y_pred))


def _macro_f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(f1_score(y_true, y_pred, average="macro", zero_division=0))


_FAMILY_FACTORY: dict[str, Callable[[int], object]] = {
    "hist_gradient_boosting": _hist_gb,
    "logistic_regression": _logistic_regression,
    "random_forest": _random_forest,
}
_METRIC_FN: dict[str, Callable[[np.ndarray, np.ndarray], float]] = {
    "balanced_accuracy": _balanced_accuracy,
    "macro_f1": _macro_f1,
}


def correctness_specs(config: OracleConfig) -> tuple[DownstreamSpec, ...]:
    """The correctness-defining family specs (primary, secondary), both on the primary metric.

    OD-1 D1: HistGradientBoosting + L2-LR. Both use the primary metric (balanced
    accuracy) so model-dependence is isolated from metric choice (OD-1 harness §4).
    """
    d = config.downstream
    metric_fn = _METRIC_FN[d.primary_metric]
    return (
        DownstreamSpec(
            d.primary_family, d.primary_metric, _FAMILY_FACTORY[d.primary_family], metric_fn
        ),
        DownstreamSpec(
            d.secondary_family, d.primary_metric, _FAMILY_FACTORY[d.secondary_family], metric_fn
        ),
    )


def probe_spec(config: OracleConfig) -> DownstreamSpec | None:
    """The optional robustness-probe family spec, or ``None`` (off by default; never feeds a*)."""
    d = config.downstream
    if d.robustness_probe_family is None:
        return None
    metric_fn = _METRIC_FN[d.primary_metric]
    return DownstreamSpec(
        d.robustness_probe_family,
        d.primary_metric,
        _FAMILY_FACTORY[d.robustness_probe_family],
        metric_fn,
    )


@dataclass(frozen=True)
class ScoreBundle:
    """Aggregated scores for one candidate (Oracle Design v1 sec.2; OD-1 D3 per-family)."""

    label: str
    per_seed_scores: tuple[float, ...]  # PRIMARY family, mean over folds per seed (backward compat)
    q_hat: float  # mean over seeds (primary)
    q_var: float  # variance over seeds (primary)
    per_family_scores: tuple[
        tuple[str, float], ...
    ]  # (family, mean) across folds/seeds (incl probe)
    # OD-1: per-seed scores per CORRECTNESS family (primary, secondary) — fed to the per-family τ.
    per_seed_by_family: tuple[tuple[str, tuple[float, ...]], ...] = ()

    def seeds_for(self, family: str) -> tuple[float, ...]:
        for fam, scores in self.per_seed_by_family:
            if fam == family:
                return scores
        return ()


def _fit_and_score(m: FoldMatrices, spec: DownstreamSpec, seed: int) -> float:
    """Held-out ``Q`` for pre-assembled matrices under one family spec; ``nan`` if degenerate."""
    if m.x_test.shape[0] == 0 or m.x_train.shape[0] == 0:
        return math.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=UndefinedMetricWarning)
        warnings.simplefilter("ignore", category=ConvergenceWarning)
        y_train = m.y_train.astype(int)
        if np.unique(y_train).size < 2:
            # Degenerate train fold: predict the single class (chance baseline).
            pred = np.full(m.x_test.shape[0], y_train[0] if y_train.size else 0)
        else:
            model = spec.model_factory(seed)
            model.fit(m.x_train, y_train)
            pred = model.predict(m.x_test)
        return spec.metric_fn(m.y_test.astype(int), pred)


class SklearnDownstream(DownstreamProcedure):
    """Concrete 𝔇 over scikit-learn estimators."""

    family = "hist_gradient_boosting"

    def evaluate(
        self,
        dataset: Dataset,
        decision_type: DecisionType,
        feature: str,
        decision_label: str,
        fold: Fold,
        *,
        seed: int,
    ) -> float:
        """Primary-family/-metric ``Q`` for one candidate on one fold (ABC method)."""
        primary = DownstreamSpec(
            "hist_gradient_boosting", "balanced_accuracy", _hist_gb, _balanced_accuracy
        )
        return self.q_for_fold(
            dataset, decision_type, feature, decision_label, fold, seed=seed, spec=primary
        )

    def q_for_fold(
        self,
        dataset: Dataset,
        decision_type: DecisionType,
        feature: str,
        decision_label: str,
        fold: Fold,
        *,
        seed: int,
        spec: DownstreamSpec,
    ) -> float:
        """Held-out ``Q`` for one (candidate, fold, seed, spec); ``nan`` if degenerate."""
        try:
            m = assemble_fold(
                dataset,
                fold,
                decision_type=decision_type,
                feature=feature,
                candidate_label=decision_label,
            )
        except PipelineError:
            return math.nan
        return _fit_and_score(m, spec, seed)


def score_candidates(
    dataset: Dataset,
    decision_type: DecisionType,
    feature: str,
    labels: Sequence[str],
    *,
    config: OracleConfig,
) -> dict[str, ScoreBundle]:
    """Score every candidate over repeated stratified k-fold (paired per seed, per family).

    Each fold's feature matrix is assembled **once** and every family is fit on it,
    so the families share folds and the assembled data (efficient + truly paired).
    """
    n = dataset.metadata.n_rows
    target = dataset.metadata.target
    if target is None:
        raise PipelineError("downstream scoring requires a target column")
    y_full = np.array([int(v) for v in dataset.load()[target]])

    specs = list(correctness_specs(config))
    correctness_families = [s.family for s in specs]
    probe = probe_spec(config)
    all_specs = [*specs, probe] if probe is not None else specs
    all_families = [s.family for s in all_specs]
    primary_family = config.downstream.primary_family

    # per (label, family) → list of per-seed mean-over-folds scores (correctness families)
    per_seed_by_fam: dict[str, dict[str, list[float]]] = {
        label: {fam: [] for fam in correctness_families} for label in labels
    }
    # per (label, family) → flat list of fold scores (aggregate, includes probe)
    agg_by_fam: dict[str, dict[str, list[float]]] = {
        label: {fam: [] for fam in all_families} for label in labels
    }

    for seed in range(config.downstream.n_seeds):
        skf = StratifiedKFold(n_splits=config.downstream.n_folds, shuffle=True, random_state=seed)
        splits = [
            (tuple(sorted(int(i) for i in tr)), tuple(sorted(int(i) for i in te)))
            for tr, te in skf.split(np.zeros((n, 1)), y_full)
        ]
        for label in labels:
            fold_scores: dict[str, list[float]] = {fam: [] for fam in all_families}
            for idx, (train_idx, test_idx) in enumerate(splits):
                fold = Fold(index=idx, train=train_idx, test=test_idx)
                try:
                    m = assemble_fold(
                        dataset,
                        fold,
                        decision_type=decision_type,
                        feature=feature,
                        candidate_label=label,
                    )
                except PipelineError:
                    continue  # degenerate fold for this candidate; all families skip it
                for spec in all_specs:
                    q = _fit_and_score(m, spec, seed)
                    if not math.isnan(q):
                        fold_scores[spec.family].append(q)
                        agg_by_fam[label][spec.family].append(q)
            for fam in correctness_families:
                scores = fold_scores[fam]
                per_seed_by_fam[label][fam].append(float(np.mean(scores)) if scores else math.nan)

    bundles: dict[str, ScoreBundle] = {}
    for label in labels:
        primary_seeds = tuple(per_seed_by_fam[label][primary_family])
        valid = np.array([s for s in primary_seeds if not math.isnan(s)], dtype=float)
        q_hat = float(valid.mean()) if valid.size else math.nan
        q_var = float(valid.var()) if valid.size else math.nan
        per_family = tuple(
            (fam, float(np.mean(vals)) if vals else math.nan)
            for fam, vals in sorted(agg_by_fam[label].items())
        )
        per_seed_by_family = tuple(
            (fam, tuple(per_seed_by_fam[label][fam])) for fam in correctness_families
        )
        bundles[label] = ScoreBundle(
            label=label,
            per_seed_scores=primary_seeds,
            q_hat=q_hat,
            q_var=q_var,
            per_family_scores=per_family,
            per_seed_by_family=per_seed_by_family,
        )
    return bundles


__all__ = [
    "DownstreamSpec",
    "ScoreBundle",
    "SklearnDownstream",
    "correctness_specs",
    "probe_spec",
    "score_candidates",
]
