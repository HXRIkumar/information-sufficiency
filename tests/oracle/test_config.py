"""Tests for the oracle configuration placeholders (Phase 4A — inert)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from aura_proto.oracle.config import DownstreamConfig, OracleConfig, TauConfig


def test_defaults_match_phase_4b_targets() -> None:
    cfg = OracleConfig()
    assert cfg.downstream.primary_family == "hist_gradient_boosting"
    # OD-1 D1: secondary correctness family is L2-LR (RandomForest demoted to probe).
    assert cfg.downstream.secondary_family == "logistic_regression"
    assert cfg.downstream.robustness_probe_family is None  # RF probe off by default
    assert cfg.downstream.primary_metric == "balanced_accuracy"
    assert cfg.downstream.secondary_metric == "macro_f1"
    assert cfg.downstream.families == ("hist_gradient_boosting", "logistic_regression")
    assert cfg.downstream.metrics == ("balanced_accuracy", "macro_f1")


def test_tau_is_ratified_for_the_synthetic_arm() -> None:
    tau = TauConfig()
    # Ratified by Confirmatory Study Design v1 §10/§13 (2026-07-03): synthetic arm
    # alpha=0.05, delta=0. Applies to the synthetic arm only; real-arm delta deferred.
    assert tau.calibrated is True
    assert tau.alpha == 0.05
    assert tau.delta == 0.0
    assert tau.synthetic_delta == 0.0  # synthetic correctness is exact


def test_scoring_disabled_by_default() -> None:
    assert OracleConfig().scoring_enabled is False


def test_tau_validation() -> None:
    with pytest.raises(ValidationError):
        TauConfig(alpha=0.0)
    with pytest.raises(ValidationError):
        TauConfig(alpha=1.0)
    with pytest.raises(ValidationError):
        TauConfig(delta=-0.1)


def test_downstream_validation() -> None:
    with pytest.raises(ValidationError):
        DownstreamConfig(n_seeds=0)
    with pytest.raises(ValidationError):
        DownstreamConfig(n_folds=1)


def test_config_is_frozen_and_forbids_extra() -> None:
    cfg = OracleConfig()
    with pytest.raises(ValidationError):
        cfg.scoring_enabled = True  # frozen
    with pytest.raises(ValidationError):
        OracleConfig(surprise=1)  # type: ignore[call-arg]


def test_fingerprint_is_jsonable() -> None:
    fp = OracleConfig().fingerprint()
    assert fp["scoring_enabled"] is False
    assert fp["downstream"]["primary_family"] == "hist_gradient_boosting"
