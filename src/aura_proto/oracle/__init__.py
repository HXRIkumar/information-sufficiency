"""Ground-truth oracle (M-ORACLE, Oracle Design v1) — Phase 4A foundations.

Phase 4A ships the oracle's **foundations only**: the leakage guard (the load-
bearing train/test-isolation invariant), the component interfaces, an oracle-side
candidate enumerator over the frozen Phase 2 taxonomy, the oracle data structures,
a configuration with inert placeholders, an acceptance-validation framework, and
the orchestration skeleton.

**Not** implemented in 4A (Phase 4B): downstream model training, candidate
scoring, τ computation, ``a*`` optimization, caching, experiment execution.

This package is truth-side: it must never import the measurement/agent side
(enforced by the independence guard).
"""

from __future__ import annotations

from .acceptance import build_phase4b_acceptance_report, phase_4b_results
from .cache import OracleCache
from .candidates import CandidateSet, enumerate_candidates
from .config import DownstreamConfig, OracleConfig, TauConfig
from .core import Oracle, is_non_comparative
from .downstream import ScoreBundle, SklearnDownstream, score_candidates
from .interfaces import DownstreamProcedure, Metric, NotImplementedDownstream
from .leakage import (
    DataDependentStep,
    DataView,
    Fold,
    FoldFit,
    LeakageError,
    LeakageGuard,
    LeakageReport,
    make_folds,
    view_for,
)
from .pipeline import FoldMatrices, PipelineError, assemble_fold
from .scoring import ScoringOracle, classify_secondary
from .tau import TauResult, compute_acceptable_set
from .transforms import DecisionTransform, build_transform, has_transform
from .validation import (
    ALL_CHECKS,
    AcceptanceReport,
    CheckResult,
    CheckSpec,
    CheckStatus,
    build_acceptance_report,
    phase_4a_results,
    run_leakage_invariant,
)
from .verification import (
    RegimeSensitivity,
    SyntheticCheck,
    agreement_rate,
    determinacy_distribution,
    perturb_feature_distribution,
    perturbation_preserves_schema,
    regime_sensitivity,
    synthetic_roundtrip_ok,
    verify_cell_suite,
    verify_synthetic,
)

__all__ = [
    "ALL_CHECKS",
    "AcceptanceReport",
    "CandidateSet",
    "CheckResult",
    "CheckSpec",
    "CheckStatus",
    "DataDependentStep",
    "DataView",
    "DecisionTransform",
    "DownstreamConfig",
    "DownstreamProcedure",
    "Fold",
    "FoldFit",
    "FoldMatrices",
    "LeakageError",
    "LeakageGuard",
    "LeakageReport",
    "Metric",
    "NotImplementedDownstream",
    "Oracle",
    "OracleCache",
    "OracleConfig",
    "PipelineError",
    "RegimeSensitivity",
    "ScoreBundle",
    "ScoringOracle",
    "SklearnDownstream",
    "SyntheticCheck",
    "TauConfig",
    "TauResult",
    "agreement_rate",
    "assemble_fold",
    "build_acceptance_report",
    "build_phase4b_acceptance_report",
    "build_transform",
    "classify_secondary",
    "compute_acceptable_set",
    "determinacy_distribution",
    "enumerate_candidates",
    "has_transform",
    "is_non_comparative",
    "make_folds",
    "perturb_feature_distribution",
    "perturbation_preserves_schema",
    "phase_4a_results",
    "phase_4b_results",
    "regime_sensitivity",
    "run_leakage_invariant",
    "score_candidates",
    "synthetic_roundtrip_ok",
    "verify_cell_suite",
    "verify_synthetic",
    "view_for",
]
