"""Confirmatory-study synthetic suite + offline OD-1 D4 verification (design phase).

Truth-side construction code for the proposed confirmatory study
(`docs/decisions/Confirmatory_Study_Design_v1.md`): seeded, replicable cell-family
generators built on the frozen primitives, and an **offline** D4 checker that runs the
real oracle to verify which planted conflict traps are data-contingent under the
tree-only primary view (OD-1 D4) — before any live claim scope is set.

**D5 discipline:** everything here is oracle-side. No agent is ever queried during
design or verification; cells are never selected or tuned on agent behavior.

This package is truth-side: it must never import ``agents`` or ``pilot``
(enforced by the independence guard).
"""

from __future__ import annotations

from aura_proto.confirmatory.d4_check import (
    D4Result,
    check_cell,
    d4_report,
    verify_families,
)
from aura_proto.confirmatory.suite import (
    CONFLICT_FAMILIES,
    CONTROL_FAMILIES,
    FAMILIES,
    build_family,
)

__all__ = [
    "CONFLICT_FAMILIES",
    "CONTROL_FAMILIES",
    "FAMILIES",
    "D4Result",
    "build_family",
    "check_cell",
    "d4_report",
    "verify_families",
]
