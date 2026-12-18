"""Tests for the oracle interfaces (Phase 4A boundary — no scoring)."""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import DecisionType
from aura_proto.datasets import generate_cell_suite
from aura_proto.oracle.interfaces import DownstreamProcedure, NotImplementedDownstream
from aura_proto.oracle.leakage import Fold


def test_not_implemented_downstream_refuses_to_score() -> None:
    proc = NotImplementedDownstream()
    assert isinstance(proc, DownstreamProcedure)
    assert proc.family == "not_implemented"
    fold = Fold(index=0, train=(0, 1, 2, 3), test=(4, 5))
    with pytest.raises(NotImplementedError, match="Phase 4B"):
        proc.evaluate(
            generate_cell_suite(base_seed=0).dataset,
            DecisionType.TRANSFORM,
            "income_usd",
            "log",
            fold,
            seed=0,
        )


def test_downstream_procedure_is_abstract() -> None:
    with pytest.raises(TypeError):
        DownstreamProcedure()  # type: ignore[abstract]
