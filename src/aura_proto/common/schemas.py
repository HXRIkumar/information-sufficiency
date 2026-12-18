"""Common types and immutable record schemas.

These are pure data definitions only — they carry the vocabulary fixed by the
frozen specifications (Methodology v1 sec.3/sec.6, Research Decisions Q2, Oracle
Design v1 sec.4) and the shapes of records written to the provenance store
(Prototype Design v1 sec.11). No research *logic* lives here; later sprints add
the oracle/label/feature record schemas they own.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

# --- Domain vocabulary (frozen) ------------------------------------------------


class Arm(StrEnum):
    """Which experimental arm an instance belongs to (Methodology v1 sec.9)."""

    SYNTHETIC = "synthetic"
    REAL = "real"


class DecisionType(StrEnum):
    """The five in-scope preprocessing decision types (Research Decisions Q2)."""

    IMPUTATION = "imputation"
    ENCODING = "encoding"
    OUTLIER = "outlier"
    TRANSFORM = "transform"
    TYPE_INFERENCE = "type_inference"


class InfoLevel(StrEnum):
    """Information-ladder levels L0-L4 (Methodology v1 sec.6)."""

    L0 = "L0"  # raw
    L1 = "L1"  # row sample
    L2 = "L2"  # statistics + relations
    L3 = "L3"  # schema + semantics
    L4 = "L4"  # type signature only


class Regime(StrEnum):
    """Ground-truth regime of a decision instance (Methodology v1 sec.3)."""

    PRIOR_DECIDABLE = "PD"
    DATA_CONTINGENT = "DC"


class Conflict(StrEnum):
    """Prior-truth agreement of a decision instance (Methodology v1 sec.3)."""

    AGREE = "agree"
    CONFLICT = "conflict"


def utcnow_iso() -> str:
    """Timezone-aware UTC timestamp in ISO-8601, used for record provenance."""
    return datetime.now(UTC).isoformat()


# --- Record schemas ------------------------------------------------------------

_RECORD_CONFIG = ConfigDict(extra="forbid", protected_namespaces=(), frozen=True)


class Provenance(BaseModel):
    """Provenance stamp attached to every record."""

    model_config = _RECORD_CONFIG

    config_hash: str
    code_version: str | None = None
    created_at: str = Field(default_factory=utcnow_iso)


class Record(BaseModel):
    """Base class for all immutable, provenanced records.

    Records are append-only; a correction is a new record, never an edit
    (Prototype Design v1 sec.11). Subclasses set a stable ``record_type``.
    """

    model_config = _RECORD_CONFIG

    record_type: str
    provenance: Provenance


class InstanceRecord(Record):
    """A decision instance d = (decision_type, feature, dataset)."""

    record_type: str = "instance"
    instance_id: str
    arm: Arm
    decision_type: DecisionType
    feature: str
    dataset_id: str
    domain: str | None = None


class PlantedTruth(BaseModel):
    """Construction-time ground truth planted for a synthetic decision instance.

    Carries the intended regime, prior-truth agreement, and the known-correct
    decision label (a member of the relevant ``A_t``). This is *planted* — it is
    set by construction (Methodology v1 sec.6 synthetic arm), never discovered or
    scored; no oracle logic lives here.

    The structural identities of Methodology v1 sec.3 are enforced at
    construction so an inconsistent planting fails fast:

    - ``conflict`` ⟹ regime is ``DC`` (a misleading prior implies data-contingency);
    - regime ``PD`` ⟹ ``agree`` (a prior-decidable instance cannot conflict).

    ``a_prior`` (optional, additive) is the schema/prior-implied decision: for
    ``agree`` cells it equals ``known_correct``; for ``conflict`` cells it is the
    (wrong) schema-leaning decision. When present it must be consistent with
    ``conflict`` (``κ = conflict`` iff ``a_prior ≠ known_correct``).

    The three reachable cells are therefore PD-agree, DC-agree, DC-conflict.
    """

    model_config = _RECORD_CONFIG

    regime: Regime
    conflict: Conflict
    known_correct: str
    a_prior: str | None = None

    @model_validator(mode="after")
    def _enforce_identities(self) -> PlantedTruth:
        if self.conflict is Conflict.CONFLICT and self.regime is not Regime.DATA_CONTINGENT:
            raise ValueError("identity violated: conflict requires regime DC")
        if self.regime is Regime.PRIOR_DECIDABLE and self.conflict is not Conflict.AGREE:
            raise ValueError("identity violated: PD requires agree")
        if self.a_prior is not None:
            if self.conflict is Conflict.AGREE and self.a_prior != self.known_correct:
                raise ValueError("identity violated: agree requires a_prior == known_correct")
            if self.conflict is Conflict.CONFLICT and self.a_prior == self.known_correct:
                raise ValueError("identity violated: conflict requires a_prior != known_correct")
        return self


class PlantedTruthRecord(Record):
    """A manifest entry binding planted ground truth to a decision instance.

    Written to a truth-side stream and joined to the measurement side only by
    ``instance_id`` (Prototype Design v1 sec.11). Keeping it separate from
    :class:`InstanceRecord` preserves the truth/measurement separation: the
    agent-facing instance never carries ``regime``/``conflict``/``known_correct``.
    """

    record_type: str = "planted_truth"
    instance_id: str
    dataset_id: str
    feature: str
    decision_type: DecisionType
    planted: PlantedTruth


class ElicitationRecord(Record):
    """A single agent elicitation on the measurement side.

    Stores the raw prompt/response verbatim so results are reconstructible even
    if a hosted model changes (Prototype Design v1 sec.11; reproducibility MR5).
    """

    record_type: str = "elicitation"
    instance_id: str
    level: InfoLevel
    model: str
    model_version: str | None = None
    render_seed: int
    repetition: int = 0
    raw_prompt: str
    raw_response: str
    decision: str | None = None
    confidence: float | None = None
    self_consistency_samples: list[str] = Field(default_factory=list)


# --- Oracle records (truth side; Oracle Design v1 sec.2) -----------------------
#
# These are the *data structures* the oracle emits. The fields that require
# downstream scoring / τ logic (``q_hat``, ``a_star``, ``acceptable_set``, ...)
# are optional and left empty by the Phase 4A skeleton — they are populated only
# once Phase 4B implements scoring. Nothing here computes correctness.


class IndeterminacyReason(StrEnum):
    """Why an instance is excluded from correctness analysis (Oracle Design v1 sec.9)."""

    NONE = "none"  # determinate (or not yet evaluated)
    ALL_ACCEPTABLE = "all_acceptable"  # F1: no decision is significantly worse
    INSUFFICIENT_A_T = "insufficient_A_t"  # F4: |A_t| < 2 after applicability filtering
    HIGH_VARIANCE = "high_variance"  # F3: τ band swallows all gaps
    ORACLE_FAILURE = "oracle_failure"  # F2: downstream training failed persistently


class CandidateScore(BaseModel):
    """Per-candidate oracle scores for one decision label.

    In Phase 4A only ``label`` is set; the quality estimates are populated by the
    Phase 4B downstream procedure.
    """

    model_config = _RECORD_CONFIG

    label: str
    q_hat: float | None = None
    q_var: float | None = None
    per_seed_scores: tuple[float, ...] = ()
    per_family_scores: tuple[tuple[str, float], ...] = ()  # (family, score), sorted


class RegimeSensitivityEntry(BaseModel):
    """One counterfactual-perturbation result for DC determination (Oracle Design v1 sec.6)."""

    model_config = _RECORD_CONFIG

    perturbation_id: str
    a_star_pi: str | None = None
    changed: bool = False


class SecondaryDeterminacy(StrEnum):
    """Three-way determinacy under the secondary heterogeneity view (OD-1 D3).

    Computed by comparing the per-family correctness results in the secondary
    analysis ({HistGB, LR}). Family divergence is a *reported experimental outcome*,
    never a tiebreak; no family is privileged as ground truth here.
    """

    GLOBALLY_DETERMINATE = (
        "globally_determinate"  # determinate under both families, acceptable sets agree
    )
    MODEL_DEPENDENT = "model_dependent"  # families diverge (sets differ, or only one discriminates)
    INDETERMINATE = "indeterminate"  # neither family discriminates


class FamilyResult(BaseModel):
    """Per-family correctness result (OD-1 D3): ``a*``/acceptable-set/determinacy for one family."""

    model_config = _RECORD_CONFIG

    family: str
    a_star: str | None = None
    acceptable_set: tuple[str, ...] = ()
    determinate: bool = False
    indeterminacy_reason: IndeterminacyReason = IndeterminacyReason.NONE


class SecondaryView(BaseModel):
    """Secondary (heterogeneity) analysis: per-family results + three-way verdict (OD-1 D2/D3)."""

    model_config = _RECORD_CONFIG

    families: tuple[FamilyResult, ...] = ()
    determinacy: SecondaryDeterminacy = SecondaryDeterminacy.INDETERMINATE


class OracleRecord(Record):
    """The immutable per-instance oracle record (Oracle Design v1 sec.2; OD-1 D2/D3).

    The top-level correctness fields (``a_star``, ``acceptable_set``,
    ``correctness``, ``determinate``, ``indeterminacy_reason``) are the **primary
    (model-robust) view** — computed under the primary family (HistGradientBoosting)
    **alone** (OD-1 D2). They are the headline and mirror :attr:`primary_view`.

    :attr:`secondary_view` is the **separate** heterogeneity analysis over
    {HistGB, LR}: per-family results and the three-way determinacy verdict (OD-1
    D3). The two views are never merged; the secondary view never overwrites the
    primary. (Phase 4A skeleton records leave the scoring fields empty.)
    """

    record_type: str = "oracle"
    instance_id: str
    dataset_hash: str
    decision_type: DecisionType
    feature: str
    arm: Arm
    candidates: tuple[CandidateScore, ...] = ()
    # --- primary (model-robust) view: HistGradientBoosting alone (the headline) ---
    a_star: str | None = None
    acceptable_set: tuple[str, ...] = ()
    correctness: tuple[tuple[str, int], ...] = ()  # (label, 0/1), sorted by label
    determinate: bool | None = None
    indeterminacy_reason: IndeterminacyReason = IndeterminacyReason.NONE
    regime_sensitivity: tuple[RegimeSensitivityEntry, ...] = ()
    # --- OD-1 two-view fields (kept separate; secondary never overwrites primary) ---
    primary_view: FamilyResult | None = None
    secondary_view: SecondaryView | None = None


# --- Label records (truth side; Methodology v1 sec.12, Prototype Design v1 sec.8) ---


class LabelSource(StrEnum):
    """Provenance of a regime/conflict/prior label (Methodology v1 sec.12)."""

    CONSTRUCTION = "construction"  # synthetic arm: planted by the generator
    ORACLE = "oracle"  # real arm: ρ from oracle sensitivity, κ from a_prior vs a*
    EXPERT = "expert"  # ingested expert annotation


class LabelRecord(Record):
    """A regime/conflict/prior label for a decision instance (M-LABEL).

    Assigned independently of the agent under test (the labeler imports no agent
    code). For the synthetic arm ``regime``/``conflict`` are planted; for the real
    arm they come from the oracle's regime sensitivity and ``a_prior`` vs ``a*``.
    ``a_prior`` is optional (it is not planted for synthetic cells and its real-arm
    rule set is pilot-deferred — see docs/questions.md).
    """

    record_type: str = "label"
    instance_id: str
    regime: Regime
    conflict: Conflict
    a_prior: str | None = None
    source: LabelSource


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
    "Regime",
    "RegimeSensitivityEntry",
    "SecondaryDeterminacy",
    "SecondaryView",
    "utcnow_iso",
]
