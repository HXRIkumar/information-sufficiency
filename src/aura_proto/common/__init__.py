"""Common foundation for the AURA prototype (Sprint 0 / Roadmap Phase A).

Re-exports the stable building blocks used across the project:
config loading, run hashing, deterministic seeds, the append-only record store,
provenance capture, the run context, and the record schemas.
"""

from __future__ import annotations

from .config import RunConfig, SeedConfig, load_config
from .hashing import content_hash, run_id, short_hash
from .logging_store import RecordStore
from .provenance import capture_environment, code_version, installed_packages
from .run_context import RunContext
from .schemas import (
    Arm,
    CandidateScore,
    Conflict,
    DecisionType,
    ElicitationRecord,
    FamilyResult,
    IndeterminacyReason,
    InfoLevel,
    InstanceRecord,
    LabelRecord,
    LabelSource,
    OracleRecord,
    PlantedTruth,
    PlantedTruthRecord,
    Provenance,
    Record,
    Regime,
    RegimeSensitivityEntry,
    SecondaryDeterminacy,
    SecondaryView,
    utcnow_iso,
)
from .seeds import SeedRegistry, derive_seed

__all__ = [
    "Arm",
    "CandidateScore",
    "Conflict",
    "DecisionType",
    "ElicitationRecord",
    "FamilyResult",
    "IndeterminacyReason",
    "InfoLevel",
    "InstanceRecord",
    "LabelRecord",
    "LabelSource",
    "OracleRecord",
    "PlantedTruth",
    "PlantedTruthRecord",
    "Provenance",
    "Record",
    "RecordStore",
    "Regime",
    "RegimeSensitivityEntry",
    "RunConfig",
    "SecondaryDeterminacy",
    "SecondaryView",
    "RunContext",
    "SeedConfig",
    "SeedRegistry",
    "capture_environment",
    "code_version",
    "content_hash",
    "derive_seed",
    "installed_packages",
    "load_config",
    "run_id",
    "short_hash",
    "utcnow_iso",
]
