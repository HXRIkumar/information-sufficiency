"""Tests for the Phase 4B acceptance battery (E-7)."""

from __future__ import annotations

from aura_proto.oracle.acceptance import build_phase4b_acceptance_report, phase_4b_results
from aura_proto.oracle.validation import ALL_CHECKS, CheckStatus


def test_results_cover_every_registered_check() -> None:
    results = phase_4b_results()
    assert {r.spec.id for r in results} == {c.id for c in ALL_CHECKS}


def test_leakage_and_scoring_checks_pass() -> None:
    by_id = {r.spec.id: r for r in phase_4b_results()}
    for cid in ("U1", "U2", "U3", "U4", "U5", "U6", "U7", "U8", "U12", "U14", "V2", "V3", "V8"):
        assert by_id[cid].status is CheckStatus.PASSED, f"{cid} should pass at 4B"


def test_synthetic_roundtrip_gate_now_passes() -> None:
    # Q-4B-4 resolved: cells are discoverable, so U9/V1 now pass and the oracle is
    # accepted for the synthetic arm. Only the non-gate pilot checks V4-V7 remain.
    report = build_phase4b_acceptance_report()
    by_id = {r.spec.id: r for r in report.results}
    assert by_id["U9"].status is CheckStatus.PASSED
    assert by_id["V1"].status is CheckStatus.PASSED
    assert report.accepted is True
    assert report.pending_gates == ()  # all gate checks pass
    # The only outstanding checks are the non-gate pilot validations V4-V7.
    pending = {r.spec.id for r in report.results if r.status is not CheckStatus.PASSED}
    assert pending == {"V4", "V5", "V6", "V7"}


def test_progress_over_phase_4a() -> None:
    # 4B passes strictly more checks than the 4A baseline.
    from aura_proto.oracle.validation import phase_4a_results

    n_4a = sum(1 for r in phase_4a_results() if r.status is CheckStatus.PASSED)
    n_4b = sum(1 for r in phase_4b_results() if r.status is CheckStatus.PASSED)
    assert n_4b > n_4a
