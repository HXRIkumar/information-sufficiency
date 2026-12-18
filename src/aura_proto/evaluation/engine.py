"""Experiment engine (Phase 5 G1) — the neutral truth×measurement convergence coordinator.

This is the one module that runs **both** sides of the study, and it is deliberately
**neither** the truth side nor the measurement side — it is the experiment *driver*, so
it sits OUTSIDE the independence guard's protected packages (``oracle``/``labeling`` and
``agents``/``pilot``). It never wires agent code into the oracle or vice versa: it runs
the truth side (``ScoringOracle`` + synthetic labeler) and the measurement side
(``pilot.run_pilot``) **independently**, and only their immutable *records* meet — at the
read-only E3 join. So the bidirectional independence invariant is preserved: ``pilot`` and
``agents`` still never import the truth side, and the truth side never imports them.

Two entrypoints:

- :func:`run_offline_rehearsal` — deterministic, offline, **gate-free**: a stub (or any
  injected) adapter drives the elicitation. Proves the full pipeline runs end to end.
- :func:`run_pilot_session` — the same flow **guarded** by an explicit
  :class:`PilotAuthorization`. It **refuses** to run unless the three research gates
  (Q-PILOT-1/2/3) are asserted cleared, mirroring the Phase 4A "refusing skeleton" (the
  oracle would not score until ``scoring_enabled``). This is an in-code tripwire against
  an *accidental* unauthorized run; the real budget ceiling is the human's responsibility
  per ``docs/decisions/Pilot_Budget_Specification_v1.md`` — this guard does not meter spend.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from aura_proto.common.provenance import code_version
from aura_proto.common.schemas import Provenance
from aura_proto.datasets.synthetic import generate_cell_suite
from aura_proto.instances import enumerate_instances
from aura_proto.labeling.labeler import label_synthetic_corpus
from aura_proto.oracle.config import OracleConfig
from aura_proto.oracle.scoring import ScoringOracle
from aura_proto.pilot.join import join_evaluations
from aura_proto.pilot.report import summarize
from aura_proto.pilot.runner import run_pilot
from aura_proto.pilot.testing import StubAdapter
from aura_proto.representation.levels import PRIMARY_LEVELS

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.agents.interface import AgentAdapter
    from aura_proto.common.logging_store import RecordStore
    from aura_proto.common.schemas import (
        ElicitationRecord,
        InfoLevel,
        LabelRecord,
        OracleRecord,
    )
    from aura_proto.oracle.config import OracleConfig as _OracleConfig
    from aura_proto.pilot.join import JoinedEvaluation


class PilotGateError(RuntimeError):
    """Raised when a live pilot session is attempted before the research gates are cleared."""


@dataclass(frozen=True)
class PilotAuthorization:
    """Explicit human clearance of the three pilot gates (Q-PILOT-1/2/3).

    Constructed by the caller only once the corresponding decisions are actually made;
    the defaults are all "unmet" so a live run cannot start by accident. This asserts the
    gates are cleared — it does not itself ratify thresholds or meter budget.
    """

    thresholds_ratified: bool = False  # Q-PILOT-1: advisor signed the ratification packet
    model_pinned: str | None = None  # Q-PILOT-2: deliberately chosen dated model snapshot
    budget_cap_usd: float | None = None  # Q-PILOT-3: confirmed hard budget ceiling

    def unmet(self) -> tuple[str, ...]:
        """The gates still not cleared (empty ⇒ authorized)."""
        gaps: list[str] = []
        if not self.thresholds_ratified:
            gaps.append("Q-PILOT-1 (advisor threshold ratification)")
        if not self.model_pinned:
            gaps.append("Q-PILOT-2 (deliberate model pin)")
        if self.budget_cap_usd is None or self.budget_cap_usd <= 0:
            gaps.append("Q-PILOT-3 (confirmed budget cap)")
        return tuple(gaps)

    @property
    def cleared(self) -> bool:
        return not self.unmet()


def require_authorization(authorization: PilotAuthorization) -> None:
    """Raise :class:`PilotGateError` unless every pilot gate is cleared."""
    unmet = authorization.unmet()
    if unmet:
        raise PilotGateError("live pilot blocked on unresolved gates: " + "; ".join(unmet))


@dataclass(frozen=True)
class PilotResult:
    """The output of one experiment run: joined evaluations + a JSON-able metrics summary.

    Also carries the raw record streams (elicitations, oracle records, labels) so an
    authorized run can persist its full provenance alongside the metrics.
    """

    joined: list[JoinedEvaluation]
    summary: dict
    n_instances: int
    n_oracle_records: int
    n_label_records: int
    n_elicitations: int
    live: bool
    elicitations: list[ElicitationRecord] = field(default_factory=list)
    oracle_records: list[OracleRecord] = field(default_factory=list)
    label_records: list[LabelRecord] = field(default_factory=list)


def _run_flow(
    adapter: AgentAdapter,
    *,
    store: RecordStore,
    base_seed: int,
    levels: Sequence[InfoLevel],
    max_instances: int | None,
    k_samples: int,
    repetitions: int,
    oracle_config: _OracleConfig | None,
    live: bool,
) -> PilotResult:
    if repetitions < 1:
        raise ValueError("repetitions must be >= 1")
    provenance = Provenance(config_hash="experiment-engine", code_version=code_version())
    suite = generate_cell_suite(base_seed=base_seed)
    generated = enumerate_instances(suite.dataset, provenance=provenance, planted=suite.planted)
    if max_instances is not None:
        generated = generated[:max_instances]

    # --- truth side (run independently) ---
    oracle = ScoringOracle(oracle_config or OracleConfig())
    oracle_records = [
        oracle.score_instance(gi.instance, suite.dataset, provenance=provenance) for gi in generated
    ]
    labels = label_synthetic_corpus(generated, provenance=provenance)

    # --- measurement side (run independently; K independent repetitions) ---
    elicitations: list[ElicitationRecord] = []
    for repetition in range(repetitions):
        elicitations.extend(
            run_pilot(
                adapter,
                store=store,
                suite=suite,
                levels=levels,
                base_seed=base_seed,
                max_instances=max_instances,
                k_samples=k_samples,
                repetition=repetition,
            )
        )

    # --- the sides meet only as data, at the read-only join ---
    joined = join_evaluations(elicitations, oracle_records, labels)
    return PilotResult(
        joined=joined,
        summary=summarize(joined),
        n_instances=len(generated),
        n_oracle_records=len(oracle_records),
        n_label_records=len(labels),
        n_elicitations=len(elicitations),
        live=live,
        elicitations=elicitations,
        oracle_records=oracle_records,
        label_records=labels,
    )


def run_offline_rehearsal(
    *,
    store: RecordStore,
    adapter: AgentAdapter | None = None,
    base_seed: int = 0,
    levels: Sequence[InfoLevel] = PRIMARY_LEVELS,
    max_instances: int | None = None,
    k_samples: int = 5,
    repetitions: int = 1,
    oracle_config: _OracleConfig | None = None,
) -> PilotResult:
    """Run the full pipeline **offline** with an injected (default stub) adapter — gate-free.

    Deterministic and network-free: proves the truth + measurement sides compose end to
    end and the join/metrics produce well-formed output on real oracle/label records. The
    agent is a stub by default, so the agent-side numbers are plumbing artifacts, not
    findings (see ``docs/Pilot_Dry_Run_Report_v1.md``).
    """
    return _run_flow(
        adapter or StubAdapter(),
        store=store,
        base_seed=base_seed,
        levels=levels,
        max_instances=max_instances,
        k_samples=k_samples,
        repetitions=repetitions,
        oracle_config=oracle_config,
        live=False,
    )


def run_pilot_session(
    adapter: AgentAdapter,
    *,
    authorization: PilotAuthorization,
    store: RecordStore,
    base_seed: int = 0,
    levels: Sequence[InfoLevel] = PRIMARY_LEVELS,
    max_instances: int | None = None,
    k_samples: int = 0,
    repetitions: int = 1,
    oracle_config: _OracleConfig | None = None,
) -> PilotResult:
    """Run the full pipeline with a (typically live) adapter — **gated** on authorization.

    Raises :class:`PilotGateError` unless ``authorization`` clears Q-PILOT-1/2/3. This is
    the in-code tripwire preventing an accidental unauthorized/uncapped live run; it runs
    the guard **before** any elicitation, so a blocked call performs no work and spends
    nothing. ``repetitions`` is the pilot's K (independent elicitation runs per instance).
    """
    require_authorization(authorization)
    return _run_flow(
        adapter,
        store=store,
        base_seed=base_seed,
        levels=levels,
        max_instances=max_instances,
        k_samples=k_samples,
        repetitions=repetitions,
        oracle_config=oracle_config,
        live=True,
    )


__all__ = [
    "PilotAuthorization",
    "PilotGateError",
    "PilotResult",
    "require_authorization",
    "run_offline_rehearsal",
    "run_pilot_session",
]
