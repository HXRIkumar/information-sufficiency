"""Regime/conflict/prior labeler (M-LABEL, Roadmap Phase 4 F1/F2).

Truth-side labeler that assigns ``ρ``/``κ``/``a_prior`` independently of the agent
under test (never imports agent code — enforced by the independence guard).

Public API:

- Labeling: :func:`label_synthetic`, :func:`label_synthetic_corpus`,
  :func:`label_real`, :func:`ingest_expert_labels`.
- Reliability: :func:`cohens_kappa`, :func:`fleiss_kappa`, :func:`meets_floor`.
- Prior engine interface (rule wording pilot-deferred, Q5):
  :class:`PriorRuleEngine`, :class:`NotImplementedPriorEngine`.
"""

from __future__ import annotations

from .labeler import (
    ingest_expert_labels,
    label_real,
    label_synthetic,
    label_synthetic_corpus,
)
from .priors import NotImplementedPriorEngine, PriorRuleEngine
from .reliability import cohens_kappa, fleiss_kappa, meets_floor

__all__ = [
    "NotImplementedPriorEngine",
    "PriorRuleEngine",
    "cohens_kappa",
    "fleiss_kappa",
    "ingest_expert_labels",
    "label_real",
    "label_synthetic",
    "label_synthetic_corpus",
    "meets_floor",
]
