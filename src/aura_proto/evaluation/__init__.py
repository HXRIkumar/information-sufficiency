"""Experiment engine (Phase 5 G1) — the neutral truth×measurement convergence coordinator.

Runs the truth side (oracle + labeler) and the measurement side (agent elicitation)
independently and joins their records. Being the experiment *driver* (neither truth nor
measurement), it may import both sides — it never wires one into the other, so the
bidirectional independence invariant on ``oracle``/``labeling`` ↔ ``agents``/``pilot`` is
preserved.

Public API:

- :func:`run_offline_rehearsal` — deterministic, offline, gate-free full-pipeline run.
- :func:`run_pilot_session` — the same flow, guarded by :class:`PilotAuthorization`
  (refuses until Q-PILOT-1/2/3 are cleared); :class:`PilotGateError` on a blocked run.
- :class:`PilotResult` — joined evaluations + a JSON-able metrics summary.
"""

from __future__ import annotations

from aura_proto.evaluation.budget import (
    BudgetExceededError,
    BudgetGuardedAdapter,
    CostModel,
    usage_totals,
)
from aura_proto.evaluation.engine import (
    PilotAuthorization,
    PilotGateError,
    PilotResult,
    require_authorization,
    run_offline_rehearsal,
    run_pilot_session,
)

__all__ = [
    "BudgetExceededError",
    "BudgetGuardedAdapter",
    "CostModel",
    "PilotAuthorization",
    "PilotGateError",
    "PilotResult",
    "require_authorization",
    "run_offline_rehearsal",
    "run_pilot_session",
    "usage_totals",
]
