"""Tests for the oracle validation framework (acceptance gate, Phase 4A)."""

from __future__ import annotations

from aura_proto.oracle.validation import (
    ALL_CHECKS,
    U_CHECKS,
    V_CHECKS,
    AcceptanceReport,
    CheckStatus,
    build_acceptance_report,
    run_leakage_invariant,
)


def test_registry_covers_all_oracle_design_checks() -> None:
    assert len(U_CHECKS) == 15  # U1..U15
    assert len(V_CHECKS) == 8  # V1..V8
    assert len(ALL_CHECKS) == 23
    ids = {c.id for c in ALL_CHECKS}
    assert {f"U{i}" for i in range(1, 16)} <= ids
    assert {f"V{i}" for i in range(1, 9)} <= ids


def test_gate_flags_match_oracle_design() -> None:
    by_id = {c.id: c for c in ALL_CHECKS}
    # All U-tests are gates.
    assert all(by_id[f"U{i}"].gate for i in range(1, 16))
    # V1-V3, V8 are hard gates; V4-V7 are characterized (not gates).
    assert all(by_id[v].gate for v in ("V1", "V2", "V3", "V8"))
    assert all(not by_id[v].gate for v in ("V4", "V5", "V6", "V7"))


def test_leakage_invariant_check_passes() -> None:
    result = run_leakage_invariant()
    assert result.spec.id == "U3"
    assert result.status is CheckStatus.PASSED


def test_phase_4a_report_is_not_accepted_but_leakage_passes() -> None:
    report = build_acceptance_report()
    assert isinstance(report, AcceptanceReport)
    # The oracle is NOT accepted at 4A (scoring gates remain).
    assert report.accepted is False
    by_id = {r.spec.id: r for r in report.results}
    # Implemented-now checks pass.
    for cid in ("U1", "U2", "U3", "U14"):
        assert by_id[cid].status is CheckStatus.PASSED
    # Scoring-dependent gates are pending.
    for cid in ("U9", "V1", "V2", "V3", "V8"):
        assert by_id[cid].status is CheckStatus.NOT_IMPLEMENTED
        assert cid in report.pending_gates


def test_summary_renders() -> None:
    text = build_acceptance_report().summary()
    assert "oracle accepted: False" in text
    assert "U3" in text and "V1" in text
