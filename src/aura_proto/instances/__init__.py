"""Decision-type registry and decision-instance generator (Roadmap Phase C, C1+C2).

Public API:

- Decision taxonomy (C1): :data:`CANONICAL_A_T`, :func:`admissible_set`,
  :func:`admissible_decisions`, :func:`applies_to_feature`, :func:`is_comparative`,
  :class:`FeatureContext`.
- Instance generation (C2): :func:`enumerate_instances`, :class:`GeneratedInstance`,
  :func:`feature_context`, :func:`instance_id`.
"""

from __future__ import annotations

from .decisions import (
    ALL_DECISION_TYPES,
    CANONICAL_A_T,
    FeatureContext,
    admissible_decisions,
    admissible_set,
    applies_to_feature,
    is_comparative,
)
from .generator import (
    GeneratedInstance,
    enumerate_instances,
    feature_context,
    instance_id,
)

__all__ = [
    "ALL_DECISION_TYPES",
    "CANONICAL_A_T",
    "FeatureContext",
    "GeneratedInstance",
    "admissible_decisions",
    "admissible_set",
    "applies_to_feature",
    "enumerate_instances",
    "feature_context",
    "instance_id",
    "is_comparative",
]
