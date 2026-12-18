"""Offline OD-1 D4 verification for the confirmatory cell candidates.

D4 requires **at least one conflict trap that is data-contingent under the tree-only
primary view**: the planted ``a_prior`` must be *excluded* from the primary acceptable
set while the planted ``known_correct`` is *included*. This module runs the real
:class:`~aura_proto.oracle.scoring.ScoringOracle` on candidate cells and reports, per
cell, whether the trap is realized under each OD-1 view — **before** any live claim
scope is set.

Strictly oracle-side (D5): no agent is queried, imported, or consulted anywhere in
this verification. Pure compute (scikit-learn); zero API calls; zero budget.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

from aura_proto.common.schemas import Provenance
from aura_proto.confirmatory.suite import CONFLICT_FAMILIES, DEFAULT_N_ROWS, build_family
from aura_proto.instances import enumerate_instances
from aura_proto.oracle.config import OracleConfig
from aura_proto.oracle.scoring import ScoringOracle

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.datasets.synthetic import SyntheticDataset


@dataclass(frozen=True)
class D4Result:
    """Oracle verdicts for one candidate cell replicate (both OD-1 views, separate)."""

    family: str
    replicate: int
    instance_id: str
    decision_type: str
    feature: str
    known_correct: str
    a_prior: str | None
    conflict: str
    # primary (tree-only) view — the D4-relevant one
    primary_a_star: str | None
    primary_acceptable: tuple[str, ...]
    primary_determinate: bool
    planted_correct_primary: bool
    trap_realized_primary: bool | None  # a_prior excluded from the primary acceptable set
    # secondary ({HistGB, LR}) view — reported separately, never merged
    secondary_determinacy: str | None
    lr_acceptable: tuple[str, ...]
    trap_realized_lr: bool | None


def check_cell(
    suite: SyntheticDataset,
    *,
    family: str,
    replicate: int,
    config: OracleConfig | None = None,
) -> D4Result:
    """Score one candidate cell with the real oracle; report both views (read-only)."""
    provenance = Provenance(config_hash="confirmatory-d4-check")
    generated = enumerate_instances(suite.dataset, provenance=provenance, planted=suite.planted)
    planted = [gi for gi in generated if gi.planted is not None]
    if len(planted) != 1:
        raise ValueError(f"expected exactly one planted cell, found {len(planted)}")
    gi = planted[0]
    truth = gi.planted.planted
    record = ScoringOracle(config or OracleConfig()).score_instance(
        gi.instance, suite.dataset, provenance=provenance
    )

    primary_acceptable = tuple(record.acceptable_set)
    a_prior = truth.a_prior
    trap_primary = None
    if a_prior is not None and a_prior != truth.known_correct:
        trap_primary = a_prior not in primary_acceptable

    lr_acceptable: tuple[str, ...] = ()
    trap_lr = None
    if record.secondary_view is not None:
        for fam in record.secondary_view.families:
            if fam.family == "logistic_regression":
                lr_acceptable = tuple(fam.acceptable_set)
                if a_prior is not None and a_prior != truth.known_correct:
                    trap_lr = a_prior not in lr_acceptable
    return D4Result(
        family=family,
        replicate=replicate,
        instance_id=gi.instance.instance_id,
        decision_type=gi.instance.decision_type.value,
        feature=gi.instance.feature,
        known_correct=truth.known_correct,
        a_prior=a_prior,
        conflict=truth.conflict.value,
        primary_a_star=record.a_star,
        primary_acceptable=primary_acceptable,
        primary_determinate=bool(record.determinate),
        planted_correct_primary=truth.known_correct in primary_acceptable or not record.determinate,
        trap_realized_primary=trap_primary,
        secondary_determinacy=(
            record.secondary_view.determinacy.value if record.secondary_view else None
        ),
        lr_acceptable=lr_acceptable,
        trap_realized_lr=trap_lr,
    )


def verify_families(
    families: Sequence[str],
    *,
    replicates: int = 2,
    n_rows: int = DEFAULT_N_ROWS,
    config: OracleConfig | None = None,
) -> list[D4Result]:
    """Run the offline D4 check over ``replicates`` seeded replicates per family."""
    results: list[D4Result] = []
    for family in families:
        for replicate in range(replicates):
            suite = build_family(family, replicate, n_rows=n_rows)
            results.append(check_cell(suite, family=family, replicate=replicate, config=config))
    return results


def d4_report(results: Sequence[D4Result]) -> dict:
    """JSON-able summary: is OD-1 D4 satisfied, and by which families?"""
    conflict = [r for r in results if r.conflict == "conflict"]
    realized = sorted(
        {
            r.family
            for r in conflict
            if r.trap_realized_primary is True and r.planted_correct_primary
        }
    )
    consistently_realized = sorted(
        family
        for family in {r.family for r in conflict}
        if all(
            r.trap_realized_primary is True and r.planted_correct_primary
            for r in conflict
            if r.family == family
        )
    )
    return {
        "d4_satisfied": bool(realized),
        "families_realizing_trap_primary": realized,
        "families_realizing_trap_primary_all_replicates": consistently_realized,
        "results": [asdict(r) for r in results],
    }


__all__ = ["CONFLICT_FAMILIES", "D4Result", "check_cell", "d4_report", "verify_families"]
