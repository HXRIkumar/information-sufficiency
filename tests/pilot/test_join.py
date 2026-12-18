"""Tests for the E3 oracle–agent join on known-answer fixtures (Phase 5B, offline)."""

from __future__ import annotations

from aura_proto.common.schemas import (
    Conflict,
    DecisionType,
    InfoLevel,
    Regime,
    SecondaryDeterminacy,
)
from aura_proto.pilot.join import join_evaluations

from .conftest import DC_AGREE, DC_CONFLICT, PD_AGREE, SECONDARY_FAMILY


def _only(evals):
    assert len(evals) == 1
    return evals[0]


def test_perfect_agent_correct_in_both_views(cells, make_elicitation) -> None:
    elic = make_elicitation(PD_AGREE, InfoLevel.L0, "numeric", confidence=0.9)
    ev = _only(join_evaluations([elic], cells.oracle, cells.labels))
    # Truth-side context carried from oracle/label records.
    assert ev.decision_type is DecisionType.TYPE_INFERENCE
    assert ev.feature == "temperature_c"
    assert ev.regime is Regime.PRIOR_DECIDABLE and ev.conflict is Conflict.AGREE
    # Primary view: in 𝒜* and equals a*.
    assert ev.agent_decided is True
    assert ev.primary.in_acceptable_set is True
    assert ev.primary.equals_a_star is True
    # Secondary view: both families accept it; determinacy carried verbatim.
    assert all(f.in_acceptable_set for f in ev.secondary.families)
    assert ev.determinacy is SecondaryDeterminacy.GLOBALLY_DETERMINATE
    # Not a conflict cell → no over-reliance flag.
    assert ev.over_reliance is None


def test_over_reliance_flag_on_conflict_cell_and_views_diverge(cells, make_elicitation) -> None:
    # Agent picks the planted (wrong) prior on the conflict cell.
    elic = make_elicitation(DC_CONFLICT, InfoLevel.L2, "leave_as_numeric", confidence=0.6)
    ev = _only(join_evaluations([elic], cells.oracle, cells.labels))
    assert ev.conflict is Conflict.CONFLICT
    assert ev.a_prior == "leave_as_numeric"
    assert ev.over_reliance is True
    # Primary (tree) accepts leave_as_numeric (H3 trap not tree-realizable) but it is not a*.
    assert ev.primary.in_acceptable_set is True
    assert ev.primary.equals_a_star is False
    # Secondary LR excludes it → the two views diverge on the SAME decision.
    lr = next(f for f in ev.secondary.families if f.family == SECONDARY_FAMILY)
    assert lr.in_acceptable_set is False
    assert ev.determinacy is SecondaryDeterminacy.MODEL_DEPENDENT


def test_conflict_cell_non_prior_decision_is_not_over_reliance(cells, make_elicitation) -> None:
    elic = make_elicitation(DC_CONFLICT, InfoLevel.L0, "one_hot")
    ev = _only(join_evaluations([elic], cells.oracle, cells.labels))
    assert ev.over_reliance is False  # decided, but not the wrong prior
    assert ev.primary.equals_a_star is True


def test_unparsed_decision_is_not_correct_and_not_dropped(cells, make_elicitation) -> None:
    elic = make_elicitation(PD_AGREE, InfoLevel.L3, None)  # unparsed → decision None
    ev = _only(join_evaluations([elic], cells.oracle, cells.labels))
    assert ev.agent_decided is False
    assert ev.primary.in_acceptable_set is False
    assert ev.primary.equals_a_star is False
    assert ev.over_reliance is None  # not a conflict cell anyway


def test_indeterminate_primary_accepts_everything(cells, make_elicitation) -> None:
    # The transform cell is indeterminate under the primary (tree) view → any label is in 𝒜*.
    elic = make_elicitation(DC_AGREE, InfoLevel.L2, "power")
    ev = _only(join_evaluations([elic], cells.oracle, cells.labels))
    assert ev.primary.determinate is False
    assert ev.primary.in_acceptable_set is True
    assert ev.primary.equals_a_star is False  # a* is None when indeterminate
    # ...but LR (secondary) accepts only log.
    lr = next(f for f in ev.secondary.families if f.family == SECONDARY_FAMILY)
    assert lr.in_acceptable_set is False


def test_elicitations_without_matching_truth_are_skipped(cells, make_elicitation) -> None:
    matched = make_elicitation(PD_AGREE, InfoLevel.L0, "numeric")
    orphan = make_elicitation("inst-unknown", InfoLevel.L0, "numeric")
    evals = join_evaluations([matched, orphan], cells.oracle, cells.labels)
    assert len(evals) == 1
    assert evals[0].instance_id == PD_AGREE
