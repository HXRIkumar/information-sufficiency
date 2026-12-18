"""Confirmatory statistics (Q12) — the pre-registered §9 analysis (post-ratification).

Public API: :func:`run_preregistered_analysis` (the single §9 entry point) plus the
component calculators (``mcnemar_exact``, ``paired_contrast``, ``logistic_slope``,
``holm``, ``instance_level_flags``, ``repetition_agreement``).
"""

from __future__ import annotations

from aura_proto.stats.confirmatory import (
    ALPHA,
    DC_FAMILIES,
    ENCODING_FAMILY,
    TRAP_FAMILIES,
    holm,
    instance_level_flags,
    logistic_slope,
    mcnemar_exact,
    paired_contrast,
    repetition_agreement,
    run_preregistered_analysis,
)

__all__ = [
    "ALPHA",
    "DC_FAMILIES",
    "ENCODING_FAMILY",
    "TRAP_FAMILIES",
    "holm",
    "instance_level_flags",
    "logistic_slope",
    "mcnemar_exact",
    "paired_contrast",
    "repetition_agreement",
    "run_preregistered_analysis",
]
