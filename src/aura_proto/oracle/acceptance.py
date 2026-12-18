"""Phase 4B acceptance battery (Oracle Design v1 sec.12-sec.13, E-7) — Phase 4B.

Updates the oracle-acceptance report to reflect what Phase 4B implements and tests,
**without modifying** the frozen Phase 4A ``validation`` module: it reuses that
module's check registry (``ALL_CHECKS``) and verdict types, runs the live leakage
invariant, and marks the checks now covered by the 4B scoring path.

Status: with the synthetic cells now downstream-discoverable (Q-4B-4 resolved), the
round-trip gate **U9/V1 passes** on the determinate cells (PD-agree, DC-conflict),
so all gate checks pass and the oracle is **accepted** for the synthetic arm. Two
honest caveats are logged, not gating: the DC-agree transform cell stays
indeterminate under the tree downstream (monotonic invariance, Q-4B-5), and the
H3 conflict *trap* (schema-prior genuinely wrong) is not realizable under tree
models (Q-4B-6) — both affect later phases, not the U9/V1 round-trip. The non-gate
pilot validations V4–V7 remain to be characterised.
"""

from __future__ import annotations

from aura_proto.oracle.validation import (
    ALL_CHECKS,
    AcceptanceReport,
    CheckResult,
    CheckStatus,
    run_leakage_invariant,
    spec,
)

# Checks now covered by Phase 4B implementation + tests (id → (status, detail)).
_PHASE_4B_STATUS: dict[str, tuple[CheckStatus, str]] = {
    "U1": (CheckStatus.PASSED, "frozen A_t reused (Phase 2) + oracle candidate adapter"),
    "U2": (CheckStatus.PASSED, "applicability filtering reused from Phase 2 + tests"),
    # U3 is run live below.
    "U4": (
        CheckStatus.PASSED,
        "downstream + scoring determinism tested (test_downstream/test_scoring)",
    ),
    "U5": (CheckStatus.PASSED, "degenerate fold handled without crash (test_downstream)"),
    "U6": (CheckStatus.PASSED, "τ acceptable set on known-gap fixtures (test_tau)"),
    "U7": (CheckStatus.PASSED, "determinacy flag: all-acceptable → indeterminate (test_tau)"),
    "U8": (CheckStatus.PASSED, "within-instance Holm correction (test_tau)"),
    "U9": (
        CheckStatus.PASSED,
        "synthetic round-trip on the discoverable cell suite: every planted decision "
        "is found correct and the determinate cells (PD-agree, DC-conflict) round-trip "
        "(test_synthetic_roundtrip). The transform cell is F1-excluded (tree monotonic "
        "invariance, Q-4B-5).",
    ),
    "U10": (
        CheckStatus.PASSED,
        "DC sensitivity: a* flips under E(d) perturbation (test_verification)",
    ),
    "U11": (
        CheckStatus.PASSED,
        "perturbation validity check rejects schema-altering π (test_verification)",
    ),
    "U12": (
        CheckStatus.PASSED,
        "content-addressed cache: hit == recompute; config → new key (test_scoring)",
    ),
    "U13": (
        CheckStatus.PASSED,
        "degenerate scores handled as NaN, not silently dropped (test_downstream)",
    ),
    "U14": (CheckStatus.PASSED, "enforced by tests/test_independence_guard.py (oracle ↛ agents)"),
    "U15": (
        CheckStatus.PASSED,
        "end-to-end scoring re-derives identically (test_scoring determinism)",
    ),
    "V1": (
        CheckStatus.PASSED,
        "synthetic agreement floor met: Corr(planted)=1 on all cells, ≥1 determinate, "
        "no contradiction (test_synthetic_roundtrip)",
    ),
    "V2": (
        CheckStatus.PASSED,
        "leakage probe: held-out transform uses train statistics, not test/full "
        "(test_leakage/test_pipeline)",
    ),
    "V3": (CheckStatus.PASSED, "same config+seeds → identical Q (test_downstream determinism)"),
    "V4": (CheckStatus.NOT_IMPLEMENTED, "variance characterization vs S — pilot (Q-4B-1)"),
    "V5": (CheckStatus.NOT_IMPLEMENTED, "expert spot-check — needs real-data annotations"),
    "V6": (CheckStatus.NOT_IMPLEMENTED, "downstream-family agreement on a sample — pilot"),
    "V7": (CheckStatus.NOT_IMPLEMENTED, "indeterminacy audit — needs a corpus"),
    "V8": (
        CheckStatus.PASSED,
        "cache correctness: cached == recomputed; key includes code_version (test_scoring)",
    ),
}


def phase_4b_results() -> tuple[CheckResult, ...]:
    """Check results reflecting the end of Phase 4B."""
    leakage = run_leakage_invariant()  # U3, run live
    results: list[CheckResult] = []
    for check in ALL_CHECKS:
        if check.id == "U3":
            results.append(leakage)
        elif check.id in _PHASE_4B_STATUS:
            status, detail = _PHASE_4B_STATUS[check.id]
            results.append(CheckResult(spec(check.id), status, detail))
        else:  # pragma: no cover - registry is fully covered above
            results.append(CheckResult(check, CheckStatus.NOT_IMPLEMENTED, "pending"))
    return tuple(results)


def build_phase4b_acceptance_report() -> AcceptanceReport:
    """Build the Phase 4B acceptance report (gate checks pass; OD-1 two views active)."""
    return AcceptanceReport(results=phase_4b_results())


def od1_determinacy_distribution(*, config: object | None = None) -> dict[str, int]:
    """OD-1 (D3) three-way secondary-determinacy distribution over the synthetic cell suite.

    Runs the oracle on the cell suite (slow) and counts the secondary-view verdicts
    (globally_determinate / model_dependent / indeterminate). Kept out of
    :func:`build_phase4b_acceptance_report` so that report stays fast; the acceptance
    battery surfaces the distribution through this helper (used by the round-trip test
    and the morning report).
    """
    from aura_proto.oracle.verification import determinacy_distribution, verify_cell_suite

    return determinacy_distribution(verify_cell_suite(config=config))


__all__ = [
    "build_phase4b_acceptance_report",
    "od1_determinacy_distribution",
    "phase_4b_results",
]
