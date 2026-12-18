"""Oracle configuration (Oracle Design v1 sec.2 / sec.7) — Phase 4A placeholders.

Holds the oracle's parameters. In Phase 4A these are **inert configuration only**:
no downstream model is trained, no τ band is computed, nothing here is executed.
The values below are the agreed Phase 4B targets; the τ parameters in particular
are pilot-set (Research Decisions v1 Q3) and remain configurable placeholders.

The downstream families and metrics are recorded as names; their concrete
estimators (HistGradientBoosting, RandomForest) and metric functions
(balanced accuracy, macro F1) are introduced in Phase 4B together with the
scikit-learn dependency decision (see docs/questions.md).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, model_validator

_FROZEN = ConfigDict(extra="forbid", frozen=True)


class TauConfig(BaseModel):
    """Statistical-indifference band parameters (Oracle Design v1 sec.7).

    **Synthetic arm: RATIFIED** (Confirmatory Study Design v1 §10/§13, signed
    2026-07-03): ``alpha = 0.05`` (per comparison, Holm within instance, as
    implemented) and ``delta = 0`` (synthetic correctness is exact by construction;
    pilot-measured agent decision variance ≈ 0). ``calibrated`` records that
    ratification and applies to the **synthetic arm only** — the only arm that
    exists; any future real-arm use requires its own δ calibration (Q-4B-1
    real-arm part stays deferred) before these values may be relied on there.
    """

    model_config = _FROZEN

    alpha: float = 0.05
    delta: float = 0.0
    synthetic_delta: float = 0.0
    # Ratified for the synthetic arm (§13, 2026-07-03). Real-arm calibration deferred.
    calibrated: bool = True

    @model_validator(mode="after")
    def _check(self) -> TauConfig:
        if not 0.0 < self.alpha < 1.0:
            raise ValueError("alpha must be in (0, 1)")
        if self.delta < 0.0 or self.synthetic_delta < 0.0:
            raise ValueError("delta values must be non-negative")
        return self


class DownstreamConfig(BaseModel):
    """Downstream procedure 𝔇 specification (Oracle Design v1 sec.5).

    Names only in Phase 4A; estimators/metrics are wired in Phase 4B.
    """

    model_config = _FROZEN

    # OD-1 D1: heterogeneous (nonlinear + linear) correctness-defining family set.
    primary_family: str = "hist_gradient_boosting"
    secondary_family: str = "logistic_regression"  # L2-LR in the OD-1 harness (was random_forest)
    primary_metric: str = (
        "balanced_accuracy"  # correctness metric for BOTH families (OD-1 harness §4)
    )
    secondary_metric: str = "macro_f1"  # declared secondary (sensitivity) metric; not gating
    # OD-1 D1: RandomForest is NOT correctness-defining; only an optional, separately
    # reported robustness probe (off by default) that NEVER feeds a*.
    robustness_probe_family: str | None = None
    n_seeds: int = 5
    n_folds: int = 5

    @model_validator(mode="after")
    def _check(self) -> DownstreamConfig:
        if self.n_seeds < 1:
            raise ValueError("n_seeds must be >= 1")
        if self.n_folds < 2:
            raise ValueError("n_folds must be >= 2")
        return self

    @property
    def families(self) -> tuple[str, str]:
        """The two correctness-defining families (primary, secondary) — OD-1 D1."""
        return (self.primary_family, self.secondary_family)

    @property
    def metrics(self) -> tuple[str, str]:
        return (self.primary_metric, self.secondary_metric)


class OracleConfig(BaseModel):
    """Top-level oracle configuration."""

    model_config = _FROZEN

    tau: TauConfig = TauConfig()
    downstream: DownstreamConfig = DownstreamConfig()
    # When True, the oracle would run the real downstream scoring path (Phase 4B).
    # Phase 4A keeps this False so the skeleton cannot accidentally "score".
    scoring_enabled: bool = False

    def fingerprint(self) -> dict[str, object]:
        """A JSON-able view for provenance/hashing (used by later phases)."""
        return self.model_dump(mode="json")


__all__ = ["DownstreamConfig", "OracleConfig", "TauConfig"]
