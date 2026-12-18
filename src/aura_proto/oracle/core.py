"""Oracle skeleton (Oracle Design v1 sec.1-sec.3) — Phase 4A.

The orchestration scaffold for the correctness oracle. In Phase 4A it performs
only the **decision-free** parts of the workflow:

1. build the feature context for an instance (reusing Phase 2),
2. enumerate the candidate decisions ``A_t`` (applicability-filtered),
3. emit a *pre-scoring* :class:`~aura_proto.common.schemas.OracleRecord` that lists
   candidates and flags non-comparative instances.

The scoring path — downstream evaluation, ``a*`` selection, the τ acceptable set,
regime sensitivity, caching — is **Phase 4B**. It is represented here only by
:meth:`Oracle.score_instance`, which refuses to run (gated by
``config.scoring_enabled``) so the skeleton can never accidentally produce a
correctness verdict. The oracle reads no agent output (independence invariant).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aura_proto.common.schemas import (
    CandidateScore,
    IndeterminacyReason,
    OracleRecord,
)
from aura_proto.instances.generator import feature_context
from aura_proto.oracle.candidates import CandidateSet, enumerate_candidates
from aura_proto.oracle.config import OracleConfig
from aura_proto.oracle.interfaces import DownstreamProcedure, NotImplementedDownstream

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import InstanceRecord, Provenance
    from aura_proto.datasets.manager import Dataset


class Oracle:
    """The correctness oracle (Phase 4A skeleton).

    Holds the configuration and a downstream procedure; defaults to a procedure
    that refuses to run so the scoring boundary is explicit.
    """

    def __init__(
        self,
        config: OracleConfig | None = None,
        *,
        downstream: DownstreamProcedure | None = None,
    ) -> None:
        self.config = config or OracleConfig()
        self.downstream = downstream or NotImplementedDownstream()

    def candidates_for(self, instance: InstanceRecord, dataset: Dataset) -> CandidateSet:
        """Enumerate the applicability-filtered candidate set for ``instance``."""
        ctx = feature_context(dataset, instance.feature)
        return enumerate_candidates(instance.decision_type, instance.feature, ctx)

    def skeleton_record(
        self, instance: InstanceRecord, dataset: Dataset, *, provenance: Provenance
    ) -> OracleRecord:
        """Emit a pre-scoring oracle record (no ``a*``/correctness/τ).

        Lists the candidate labels and marks non-comparative instances; all
        scoring fields are left empty for Phase 4B to populate.
        """
        cset = self.candidates_for(instance, dataset)
        candidates = tuple(CandidateScore(label=label) for label in cset.admissible)
        return OracleRecord(
            provenance=provenance,
            instance_id=instance.instance_id,
            dataset_hash=dataset.content_hash,
            decision_type=instance.decision_type,
            feature=instance.feature,
            arm=instance.arm,
            candidates=candidates,
            a_star=None,
            acceptable_set=(),
            correctness=(),
            determinate=None,
            indeterminacy_reason=cset.indeterminacy_reason,
        )

    def score_instance(
        self, instance: InstanceRecord, dataset: Dataset, *, provenance: Provenance
    ) -> OracleRecord:
        """Full oracle scoring — **Phase 4B**. Refuses to run in Phase 4A.

        Raises:
            NotImplementedError: always in Phase 4A; the scoring path (downstream
                evaluation, ``a*``, τ band, regime sensitivity) is not implemented
                and ``config.scoring_enabled`` guards against accidental use.
        """
        if not self.config.scoring_enabled:
            raise NotImplementedError(
                "oracle scoring is Phase 4B and config.scoring_enabled is False; "
                "Phase 4A provides the leakage guard, interfaces, candidate "
                "registry, data structures, and skeleton only"
            )
        raise NotImplementedError(  # pragma: no cover - unreachable until 4B
            "Phase 4B: downstream Q, a* selection, τ acceptable set, regime sensitivity"
        )


def is_non_comparative(record: OracleRecord) -> bool:
    """Whether ``record`` was flagged non-comparative (``|A_t| < 2``)."""
    return record.indeterminacy_reason is IndeterminacyReason.INSUFFICIENT_A_T


__all__ = ["Oracle", "is_non_comparative"]
