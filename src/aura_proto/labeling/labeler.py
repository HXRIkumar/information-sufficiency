"""Regime/conflict/prior labeler (M-LABEL, Methodology v1 sec.11-12, F1/F2) — Phase 4.

Assigns ``ρ`` (regime) and ``κ`` (prior–truth conflict) **independently of the
agent under test** (this package imports no agent code; the independence guard
enforces it). Three label sources (Methodology v1 sec.12):

- **construction** — synthetic arm: ``ρ``/``κ`` are read from the planted truth;
- **oracle** — real arm: ``ρ`` from the oracle's regime sensitivity, ``κ`` from
  ``a_prior`` vs ``a*`` (the oracle supplies ``a*``; ``a_prior`` comes from the
  rule engine / expert annotation — pilot-deferred wording, Q5);
- **expert** — ingested expert annotations.

The structural identity ``κ = conflict ⟹ ρ = DC`` (Methodology v1 sec.3) is
enforced when deriving real-arm labels.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Any

from aura_proto.common.schemas import Conflict, LabelRecord, LabelSource, Regime

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import InstanceRecord, Provenance
    from aura_proto.instances.generator import GeneratedInstance


def label_synthetic(generated: GeneratedInstance, *, provenance: Provenance) -> LabelRecord:
    """Label a synthetic instance from its planted truth (source = construction)."""
    if generated.planted is None:
        raise ValueError(f"instance {generated.instance.instance_id} has no planted truth to label")
    truth = generated.planted.planted
    return LabelRecord(
        provenance=provenance,
        instance_id=generated.instance.instance_id,
        regime=truth.regime,
        conflict=truth.conflict,
        a_prior=truth.a_prior,  # planted in the synthetic manifest (Q-LABEL-1 resolved)
        source=LabelSource.CONSTRUCTION,
    )


def label_real(
    instance: InstanceRecord,
    *,
    a_prior: str,
    a_star: str | None,
    dc_signal: bool,
    provenance: Provenance,
) -> LabelRecord:
    """Derive a real-arm label from ``a_prior``, the oracle's ``a*``, and the DC-signal.

    ``κ = conflict`` iff ``a_prior ≠ a*``; ``ρ = DC`` iff the DC-signal fired *or*
    ``κ = conflict`` (the ``conflict ⟹ DC`` identity, Methodology v1 sec.3).
    """
    conflict = Conflict.CONFLICT if a_prior != a_star else Conflict.AGREE
    regime = (
        Regime.DATA_CONTINGENT
        if (dc_signal or conflict is Conflict.CONFLICT)
        else Regime.PRIOR_DECIDABLE
    )
    return LabelRecord(
        provenance=provenance,
        instance_id=instance.instance_id,
        regime=regime,
        conflict=conflict,
        a_prior=a_prior,
        source=LabelSource.ORACLE,
    )


def ingest_expert_labels(
    rows: Iterable[dict[str, Any]], *, provenance: Provenance
) -> list[LabelRecord]:
    """Map expert-annotation rows to label records (source = expert).

    Each row needs ``instance_id``, ``regime``, ``conflict``; ``a_prior`` optional.
    A thin CSV reader can produce ``rows``; the mapping is kept file-IO-free here
    so it is deterministic and unit-testable.
    """
    records: list[LabelRecord] = []
    for row in rows:
        records.append(
            LabelRecord(
                provenance=provenance,
                instance_id=row["instance_id"],
                regime=Regime(row["regime"]),
                conflict=Conflict(row["conflict"]),
                a_prior=row.get("a_prior"),
                source=LabelSource.EXPERT,
            )
        )
    return records


def label_synthetic_corpus(
    generated: Sequence[GeneratedInstance], *, provenance: Provenance
) -> list[LabelRecord]:
    """Label every planted instance in a synthetic corpus (skips unplanted ones)."""
    return [
        label_synthetic(gi, provenance=provenance) for gi in generated if gi.planted is not None
    ]


__all__ = [
    "ingest_expert_labels",
    "label_real",
    "label_synthetic",
    "label_synthetic_corpus",
]
