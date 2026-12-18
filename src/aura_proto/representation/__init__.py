"""Information representation builder (M-REP, Roadmap Phase C, C3+C4).

Renders the agent-facing view ``R_ℓ(d)`` of a decision instance at every
information level ``L0..L4`` as a deterministic, pure function of
``(dataset, feature, level, render_seed)``.

Public API:

- Level metadata: :data:`LEVEL_SPECS`, :data:`PRIMARY_LEVELS`,
  :data:`SECONDARY_LEVELS`, :data:`LADDER_ORDER`, :func:`is_primary`,
  :func:`level_spec`, :class:`LevelSpec`.
- Builder: :class:`RepresentationBuilder`, :func:`build_representation`,
  :class:`Representation`, and the view/stat models (:class:`ColumnView`,
  :class:`ColumnStats`, :class:`NumericStats`, :class:`CategoricalStats`,
  :class:`Relation`).
"""

from __future__ import annotations

from .builder import (
    DEFAULT_SAMPLE_SIZE,
    DEFAULT_TOP_K,
    CategoricalStats,
    ColumnStats,
    ColumnView,
    NumericStats,
    Relation,
    Representation,
    RepresentationBuilder,
    build_representation,
)
from .levels import (
    LADDER_ORDER,
    LEVEL_SPECS,
    PRIMARY_LEVELS,
    SECONDARY_LEVELS,
    LevelSpec,
    is_primary,
    level_spec,
)

__all__ = [
    "DEFAULT_SAMPLE_SIZE",
    "DEFAULT_TOP_K",
    "LADDER_ORDER",
    "LEVEL_SPECS",
    "PRIMARY_LEVELS",
    "SECONDARY_LEVELS",
    "CategoricalStats",
    "ColumnStats",
    "ColumnView",
    "LevelSpec",
    "NumericStats",
    "Relation",
    "Representation",
    "RepresentationBuilder",
    "build_representation",
    "is_primary",
    "level_spec",
]
