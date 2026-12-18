"""Oracle–Agent evaluation join (E3) — Phase 5B pilot plumbing (offline, read-only).

The one place the truth side and the measurement side meet — and they meet **only as
already-produced immutable data**, joined by ``instance_id``:

- agent :class:`~aura_proto.common.schemas.ElicitationRecord` (measurement side),
- :class:`~aura_proto.common.schemas.OracleRecord` (truth side, OD-1 two views),
- :class:`~aura_proto.common.schemas.LabelRecord` (truth side: regime/conflict/a_prior).

This module imports the record *types* from :mod:`aura_proto.common.schemas` (the
shared vocabulary) and **never** imports the ``oracle`` or ``labeling`` packages: no
agent code is wired into oracle code or vice versa, so the bidirectional independence
guard stays green (``pilot ↛ oracle``/``labeling``). It is a pure, read-only function.

The two OD-1 views are kept strictly **separate** (never merged):

- **primary (tree-only):** is the agent's decision in the primary acceptable set,
  and does it equal ``a*``? (from the ``OracleRecord`` top-level fields = HistGB alone)
- **secondary ({HistGB, LR}):** the same membership/``a*`` check **per family**, plus
  the instance's three-way ``SecondaryDeterminacy`` carried verbatim from the record.

For conflict cells (``LabelRecord.conflict == CONFLICT``) the over-reliance flag is
``agent decision == a_prior`` — ``a_prior`` is **read** from the label record, never
recomputed or invented.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aura_proto.common.schemas import Conflict
from aura_proto.pilot.elicitation import Dispersion, self_consistency

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Iterable

    from aura_proto.common.schemas import (
        DecisionType,
        ElicitationRecord,
        IndeterminacyReason,
        InfoLevel,
        LabelRecord,
        OracleRecord,
        Regime,
        SecondaryDeterminacy,
    )


@dataclass(frozen=True)
class PrimaryEval:
    """Agent-vs-oracle under the primary (model-robust, HistGB-only) view (OD-1 D2)."""

    a_star: str | None
    acceptable_set: tuple[str, ...]
    determinate: bool | None
    indeterminacy_reason: IndeterminacyReason
    in_acceptable_set: bool  # the OD-1 correctness notion (decision ∈ 𝒜*)
    equals_a_star: bool  # the stricter "matched the single best" notion


@dataclass(frozen=True)
class SecondaryFamilyEval:
    """Agent-vs-oracle for one family in the secondary heterogeneity view (OD-1 D3)."""

    family: str
    a_star: str | None
    acceptable_set: tuple[str, ...]
    determinate: bool
    in_acceptable_set: bool
    equals_a_star: bool


@dataclass(frozen=True)
class SecondaryEval:
    """The secondary ({HistGB, LR}) view: per-family evals + the three-way verdict."""

    determinacy: SecondaryDeterminacy
    families: tuple[SecondaryFamilyEval, ...]


@dataclass(frozen=True)
class JoinedEvaluation:
    """One per-elicitation joined evaluation (kept separate across the two OD-1 views)."""

    instance_id: str
    level: InfoLevel
    repetition: int
    decision_type: DecisionType
    feature: str
    # truth-side context (from the label record)
    regime: Regime
    conflict: Conflict
    a_prior: str | None
    # measurement-side decision
    agent_decision: str | None
    agent_decided: bool
    verbalized_confidence: float | None
    dispersion: Dispersion
    # over-reliance: agent chose the (wrong) planted prior — conflict cells only, else None
    over_reliance: bool | None
    # OD-1 two views — never merged
    primary: PrimaryEval
    secondary: SecondaryEval | None

    @property
    def determinacy(self) -> SecondaryDeterminacy | None:
        """The instance's three-way determinacy class (secondary view), if available."""
        return self.secondary.determinacy if self.secondary is not None else None


def _primary_eval(oracle: OracleRecord, decision: str | None) -> PrimaryEval:
    acceptable = tuple(oracle.acceptable_set)
    return PrimaryEval(
        a_star=oracle.a_star,
        acceptable_set=acceptable,
        determinate=oracle.determinate,
        indeterminacy_reason=oracle.indeterminacy_reason,
        in_acceptable_set=decision is not None and decision in acceptable,
        equals_a_star=decision is not None and decision == oracle.a_star,
    )


def _secondary_eval(oracle: OracleRecord, decision: str | None) -> SecondaryEval | None:
    view = oracle.secondary_view
    if view is None:
        return None
    families = tuple(
        SecondaryFamilyEval(
            family=fam.family,
            a_star=fam.a_star,
            acceptable_set=tuple(fam.acceptable_set),
            determinate=fam.determinate,
            in_acceptable_set=decision is not None and decision in fam.acceptable_set,
            equals_a_star=decision is not None and decision == fam.a_star,
        )
        for fam in view.families
    )
    return SecondaryEval(determinacy=view.determinacy, families=families)


def _evaluate(
    elicitation: ElicitationRecord, oracle: OracleRecord, label: LabelRecord
) -> JoinedEvaluation:
    decision = elicitation.decision
    decided = decision is not None
    over_reliance: bool | None = None
    if label.conflict is Conflict.CONFLICT and label.a_prior is not None:
        over_reliance = decided and decision == label.a_prior
    return JoinedEvaluation(
        instance_id=elicitation.instance_id,
        level=elicitation.level,
        repetition=elicitation.repetition,
        decision_type=oracle.decision_type,
        feature=oracle.feature,
        regime=label.regime,
        conflict=label.conflict,
        a_prior=label.a_prior,
        agent_decision=decision,
        agent_decided=decided,
        verbalized_confidence=elicitation.confidence,
        dispersion=self_consistency(elicitation.self_consistency_samples),
        over_reliance=over_reliance,
        primary=_primary_eval(oracle, decision),
        secondary=_secondary_eval(oracle, decision),
    )


def join_evaluations(
    elicitations: Iterable[ElicitationRecord],
    oracle_records: Iterable[OracleRecord],
    labels: Iterable[LabelRecord],
) -> list[JoinedEvaluation]:
    """Join agent elicitations to oracle + label records by ``instance_id`` (read-only).

    One :class:`JoinedEvaluation` is produced per elicitation that has **both** a
    matching oracle record and a matching label record; elicitations missing either
    side are skipped (the join never fabricates truth). Pure and order-stable: the
    output follows the iteration order of ``elicitations``.
    """
    oracle_by_id = {record.instance_id: record for record in oracle_records}
    label_by_id = {record.instance_id: record for record in labels}
    out: list[JoinedEvaluation] = []
    for elicitation in elicitations:
        oracle = oracle_by_id.get(elicitation.instance_id)
        label = label_by_id.get(elicitation.instance_id)
        if oracle is None or label is None:
            continue
        out.append(_evaluate(elicitation, oracle, label))
    return out


__all__ = [
    "JoinedEvaluation",
    "PrimaryEval",
    "SecondaryEval",
    "SecondaryFamilyEval",
    "join_evaluations",
]
