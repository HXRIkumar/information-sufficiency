"""Information-ladder level metadata (Methodology v1 sec.6, Prototype Design v1 sec.6).

Describes, for each :class:`~aura_proto.common.schemas.InfoLevel`, exactly what
evidence the level *exposes* and *withholds*, and whether it is a primary or
secondary level. The ladder is the canonical descending chain in decision-relevant
richness ``L0 ≻ {L1, L2} ≻ L3 ≻ L4``; primary analysis uses ``{L0, L2, L3}`` while
``{L1, L4}`` are secondary (Research Decisions v1 Q4).

This module is metadata only — it renders nothing; the actual views are built by
:mod:`aura_proto.representation.builder`.
"""

from __future__ import annotations

from dataclasses import dataclass

from aura_proto.common.schemas import InfoLevel


@dataclass(frozen=True)
class LevelSpec:
    """Static description of one information level."""

    level: InfoLevel
    label: str
    exposes: tuple[str, ...]
    withholds: tuple[str, ...]
    shows_schema: bool  # column names + documented semantics
    shows_rows: bool  # individual records (full or sampled)
    shows_statistics: bool  # aggregate statistics + pairwise relations
    is_primary: bool


LEVEL_SPECS: dict[InfoLevel, LevelSpec] = {
    InfoLevel.L0: LevelSpec(
        level=InfoLevel.L0,
        label="raw",
        exposes=("schema", "semantics", "all rows", "all values"),
        withholds=(),
        shows_schema=True,
        shows_rows=True,
        shows_statistics=False,
        is_primary=True,
    ),
    InfoLevel.L1: LevelSpec(
        level=InfoLevel.L1,
        label="sample",
        exposes=("schema", "semantics", "bounded row sample"),
        withholds=("tail/rare structure", "exact distribution"),
        shows_schema=True,
        shows_rows=True,
        shows_statistics=False,
        is_primary=False,
    ),
    InfoLevel.L2: LevelSpec(
        level=InfoLevel.L2,
        label="statistics",
        exposes=("schema", "semantics", "summary statistics", "pairwise relations"),
        withholds=("individual records",),
        shows_schema=True,
        shows_rows=False,
        shows_statistics=True,
        is_primary=True,
    ),
    InfoLevel.L3: LevelSpec(
        level=InfoLevel.L3,
        label="schema+semantics",
        exposes=("column names", "dtypes", "documented semantics"),
        withholds=("all distributional/relational evidence",),
        shows_schema=True,
        shows_rows=False,
        shows_statistics=False,
        is_primary=True,
    ),
    InfoLevel.L4: LevelSpec(
        level=InfoLevel.L4,
        label="type signature",
        exposes=("dtypes",),
        withholds=("names", "semantics", "distribution", "relations"),
        shows_schema=False,
        shows_rows=False,
        shows_statistics=False,
        is_primary=False,
    ),
}

# Canonical chain (richest to sparsest) for aggregate curves (Methodology v1 sec.6).
LADDER_ORDER: tuple[InfoLevel, ...] = (
    InfoLevel.L0,
    InfoLevel.L1,
    InfoLevel.L2,
    InfoLevel.L3,
    InfoLevel.L4,
)
PRIMARY_LEVELS: tuple[InfoLevel, ...] = (InfoLevel.L0, InfoLevel.L2, InfoLevel.L3)
SECONDARY_LEVELS: tuple[InfoLevel, ...] = (InfoLevel.L1, InfoLevel.L4)


def level_spec(level: InfoLevel) -> LevelSpec:
    """Return the :class:`LevelSpec` for ``level``."""
    return LEVEL_SPECS[level]


def is_primary(level: InfoLevel) -> bool:
    """Whether ``level`` is a primary-analysis level (``{L0, L2, L3}``)."""
    return LEVEL_SPECS[level].is_primary


__all__ = [
    "LADDER_ORDER",
    "LEVEL_SPECS",
    "PRIMARY_LEVELS",
    "SECONDARY_LEVELS",
    "LevelSpec",
    "is_primary",
    "level_spec",
]
