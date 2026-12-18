"""Pilot measurement plumbing (Phase 5B, E1–E4) — offline, built to the oracle–agent join.

The deterministic, offline path the pilot needs (Pilot Spec §4/§5/§12), stopping at
the boundary where running it would require a research gate (Q-PILOT-1/2/3). Nothing
here makes a live API call, runs the real pilot, spends budget, or interprets results.

Public API:

- **E1 runner:** :func:`run_pilot` — multi-instance × multi-level elicitation.
- **E2 self-consistency:** :class:`Dispersion`, :func:`self_consistency`,
  :func:`draw_samples`, :func:`sample_labels`, :class:`SupportsSampling`, ``UNPARSED``.
- **E3 join (read-only):** :func:`join_evaluations` and the result dataclasses
  :class:`JoinedEvaluation`, :class:`PrimaryEval`, :class:`SecondaryEval`,
  :class:`SecondaryFamilyEval`.
- **E4 metrics (pure):** :func:`accuracy_by_level`, :func:`pooled_accuracy_by_level`,
  :func:`over_reliance_rate`, :func:`over_reliance_by_level`,
  :func:`confidence_by_determinacy`, :func:`determinacy_distribution`,
  :func:`secondary_families`, :func:`primary_correct`, :func:`family_correct`.
- **Fixtures:** :class:`StubAdapter` (offline, deterministic).

This package is strictly measurement-side. The elicitation path (``runner``,
``elicitation``, ``testing``) never imports ``oracle``/``labeling``; the E3 ``join``
reads oracle/label records purely as data (record types from ``common.schemas``),
never importing those packages — the bidirectional independence guard stays green.
"""

from __future__ import annotations

from aura_proto.pilot.elicitation import (
    UNPARSED,
    Dispersion,
    SupportsSampling,
    draw_samples,
    sample_labels,
    self_consistency,
)
from aura_proto.pilot.join import (
    JoinedEvaluation,
    PrimaryEval,
    SecondaryEval,
    SecondaryFamilyEval,
    join_evaluations,
)
from aura_proto.pilot.metrics import (
    AccuracyPoint,
    ConfidenceRegimeRow,
    OverReliancePoint,
    accuracy_by_level,
    confidence_by_determinacy,
    determinacy_distribution,
    family_correct,
    over_reliance_by_level,
    over_reliance_rate,
    pooled_accuracy_by_level,
    primary_correct,
    secondary_families,
)
from aura_proto.pilot.report import summarize
from aura_proto.pilot.runner import run_pilot
from aura_proto.pilot.testing import StubAdapter

__all__ = [
    "UNPARSED",
    "AccuracyPoint",
    "ConfidenceRegimeRow",
    "Dispersion",
    "JoinedEvaluation",
    "OverReliancePoint",
    "PrimaryEval",
    "SecondaryEval",
    "SecondaryFamilyEval",
    "StubAdapter",
    "SupportsSampling",
    "accuracy_by_level",
    "confidence_by_determinacy",
    "determinacy_distribution",
    "draw_samples",
    "family_correct",
    "join_evaluations",
    "over_reliance_by_level",
    "over_reliance_rate",
    "pooled_accuracy_by_level",
    "primary_correct",
    "run_pilot",
    "sample_labels",
    "secondary_families",
    "self_consistency",
    "summarize",
]
