"""Tests for information-ladder level metadata (Phase 3 / Methodology v1 sec.6)."""

from __future__ import annotations

from aura_proto.common.schemas import InfoLevel
from aura_proto.representation.levels import (
    LADDER_ORDER,
    LEVEL_SPECS,
    PRIMARY_LEVELS,
    SECONDARY_LEVELS,
    is_primary,
    level_spec,
)


def test_all_levels_have_specs() -> None:
    assert set(LEVEL_SPECS) == set(InfoLevel)


def test_primary_and_secondary_partition() -> None:
    assert PRIMARY_LEVELS == (InfoLevel.L0, InfoLevel.L2, InfoLevel.L3)
    assert SECONDARY_LEVELS == (InfoLevel.L1, InfoLevel.L4)
    # The two sets partition the ladder.
    assert set(PRIMARY_LEVELS) | set(SECONDARY_LEVELS) == set(InfoLevel)
    assert not (set(PRIMARY_LEVELS) & set(SECONDARY_LEVELS))


def test_is_primary() -> None:
    assert is_primary(InfoLevel.L0)
    assert is_primary(InfoLevel.L2)
    assert is_primary(InfoLevel.L3)
    assert not is_primary(InfoLevel.L1)
    assert not is_primary(InfoLevel.L4)


def test_ladder_order_is_canonical() -> None:
    assert LADDER_ORDER == (
        InfoLevel.L0,
        InfoLevel.L1,
        InfoLevel.L2,
        InfoLevel.L3,
        InfoLevel.L4,
    )


def test_evidence_flags_per_level() -> None:
    # Rows: only L0 and L1 show individual records.
    assert {lvl for lvl, s in LEVEL_SPECS.items() if s.shows_rows} == {InfoLevel.L0, InfoLevel.L1}
    # Statistics: only L2.
    assert {lvl for lvl, s in LEVEL_SPECS.items() if s.shows_statistics} == {InfoLevel.L2}
    # Schema (names+semantics): present everywhere except L4.
    assert {lvl for lvl, s in LEVEL_SPECS.items() if s.shows_schema} == {
        InfoLevel.L0,
        InfoLevel.L1,
        InfoLevel.L2,
        InfoLevel.L3,
    }


def test_l0_withholds_nothing_l4_withholds_names() -> None:
    assert level_spec(InfoLevel.L0).withholds == ()
    assert "names" in level_spec(InfoLevel.L4).withholds
    assert "individual records" in level_spec(InfoLevel.L2).withholds
