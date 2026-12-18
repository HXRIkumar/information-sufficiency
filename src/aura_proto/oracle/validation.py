"""Oracle validation framework (Oracle Design v1 sec.12 V1-V8 / sec.13 U1-U15) — Phase 4A.

The oracle may not be used by any experiment until its acceptance battery passes
(the **oracle acceptance gate**). This module is the framework that tracks that
battery: a declarative registry of every U-test and V-validation with its gate
status, a runnable check for the leakage invariant that is already implemented,
and an :class:`AcceptanceReport` that computes whether the oracle is accepted.

Phase 4A wires the checks that are genuinely satisfiable now (the leakage guard
U3, enumeration/applicability U1/U2 from Phase 2, independence U14) and marks the
rest ``NOT_IMPLEMENTED`` — they require the Phase 4B scoring path. The report
therefore shows ``accepted = False`` with the precise list of pending gates.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from aura_proto.oracle.leakage import LeakageError, LeakageGuard, make_folds


class CheckStatus(StrEnum):
    """Status of a single validation check."""

    PASSED = "passed"
    FAILED = "failed"
    NOT_IMPLEMENTED = "not_implemented"  # awaiting a later phase
    CHARACTERIZED = "characterized"  # measured & acceptable (for non-gate V4-V7)
    SKIPPED = "skipped"


@dataclass(frozen=True)
class CheckSpec:
    """Static description of a required check."""

    id: str
    description: str
    gate: bool  # True if it hard-blocks oracle acceptance


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a check at the current implementation stage."""

    spec: CheckSpec
    status: CheckStatus
    detail: str = ""


# Unit tests required before use (Oracle Design v1 sec.13). All are gates.
U_CHECKS: tuple[CheckSpec, ...] = (
    CheckSpec("U1", "A_t enumeration: correct canonical set per type", gate=True),
    CheckSpec("U2", "applicability filtering (target/log/|A_t|<2)", gate=True),
    CheckSpec("U3", "leakage guard: data-dependent steps fit on train fold only", gate=True),
    CheckSpec("U4", "determinism: identical Q for same seed/config", gate=True),
    CheckSpec("U5", "degenerate fold handled without crash", gate=True),
    CheckSpec("U6", "τ acceptable set on known-gap fixtures", gate=True),
    CheckSpec("U7", "determinacy flag (all-acceptable → indeterminate)", gate=True),
    CheckSpec("U8", "within-instance Holm multiplicity correction", gate=True),
    CheckSpec("U9", "synthetic round-trip: discovered a* == planted a*", gate=True),
    CheckSpec("U10", "DC sensitivity: a* flips for DC not PD", gate=True),
    CheckSpec("U11", "perturbation validity: semantics-altering π rejected", gate=True),
    CheckSpec("U12", "caching: hit equals recompute; code-version → new key", gate=True),
    CheckSpec("U13", "failure handling: nothing silently dropped", gate=True),
    CheckSpec("U14", "independence: no agent → oracle dependency path", gate=True),
    CheckSpec("U15", "reproducibility: full oracle re-derives identically", gate=True),
)

# Validation strategy (Oracle Design v1 sec.12). V1-V3, V8 are hard gates;
# V4-V7 must be characterized and acceptable (not pass/fail gates).
V_CHECKS: tuple[CheckSpec, ...] = (
    CheckSpec("V1", "synthetic round-trip agreement floor (gate)", gate=True),
    CheckSpec("V2", "leakage probe: Q penalizes the leaking decision (gate)", gate=True),
    CheckSpec("V3", "determinism: same config+seeds → identical Q (gate)", gate=True),
    CheckSpec("V4", "variance characterization vs S → set δ", gate=False),
    CheckSpec("V5", "expert spot-check agreement above chance", gate=False),
    CheckSpec("V6", "downstream-family agreement on a* sample", gate=False),
    CheckSpec("V7", "indeterminacy audit: exclusion not regime-biased", gate=False),
    CheckSpec("V8", "cache correctness: cached == recomputed (gate)", gate=True),
)

ALL_CHECKS: tuple[CheckSpec, ...] = U_CHECKS + V_CHECKS

_BY_ID: dict[str, CheckSpec] = {c.id: c for c in ALL_CHECKS}


def spec(check_id: str) -> CheckSpec:
    """Return the :class:`CheckSpec` for ``check_id``."""
    return _BY_ID[check_id]


def run_leakage_invariant() -> CheckResult:
    """Execute the leakage-guard invariant (U3) at runtime.

    Verifies fold disjointness/coverage and that the guard's audit *detects* a fit
    that consumes non-train rows while *passing* a train-only fit. This is a real
    check of the implemented isolation mechanism (no scoring required).
    """
    try:
        folds = make_folds(6, k=3, seed=0)
        for fold in folds:
            assert set(fold.train).isdisjoint(fold.test), "train/test overlap"
            assert set(fold.train) | set(fold.test) == set(range(6)), "folds do not cover rows"
        guard = LeakageGuard()
        fold = folds[0]
        detected = False
        try:
            guard.audit(fold.all_indices, fold)  # includes test rows → must raise
        except LeakageError:
            detected = True
        assert detected, "guard failed to detect a fit on non-train rows"
        guard.audit(fold.train, fold)  # train subset → must not raise
    except Exception as exc:  # noqa: BLE001 - any failure means the gate is not met
        return CheckResult(spec("U3"), CheckStatus.FAILED, f"leakage invariant failed: {exc}")
    return CheckResult(
        spec("U3"),
        CheckStatus.PASSED,
        "fold disjointness + audit detects non-train fit and passes train-only fit",
    )


def phase_4a_results() -> tuple[CheckResult, ...]:
    """Check results reflecting what is implemented at the end of Phase 4A.

    Satisfiable now: U3 (leakage guard, run live), U1/U2 (Phase 2 registry +
    applicability), U14 (independence guard test). Everything that needs the
    scoring path is ``NOT_IMPLEMENTED``.
    """
    implemented: dict[str, CheckResult] = {}

    leakage = run_leakage_invariant()
    implemented[leakage.spec.id] = leakage
    implemented["U1"] = CheckResult(
        spec("U1"), CheckStatus.PASSED, "frozen A_t reused from instances.decisions (Phase 2)"
    )
    implemented["U2"] = CheckResult(
        spec("U2"), CheckStatus.PASSED, "applicability filtering reused from Phase 2 + tests"
    )
    implemented["U14"] = CheckResult(
        spec("U14"),
        CheckStatus.PASSED,
        "enforced by tests/test_independence_guard.py (oracle ↛ agents)",
    )

    results: list[CheckResult] = []
    for check in ALL_CHECKS:
        if check.id in implemented:
            results.append(implemented[check.id])
        else:
            results.append(
                CheckResult(check, CheckStatus.NOT_IMPLEMENTED, "requires Phase 4B scoring path")
            )
    return tuple(results)


@dataclass(frozen=True)
class AcceptanceReport:
    """Aggregate of all check results with the oracle-acceptance verdict."""

    results: tuple[CheckResult, ...]

    @property
    def gate_results(self) -> tuple[CheckResult, ...]:
        return tuple(r for r in self.results if r.spec.gate)

    @property
    def accepted(self) -> bool:
        """The oracle is accepted only if every gate check has passed."""
        return all(r.status is CheckStatus.PASSED for r in self.gate_results)

    @property
    def pending_gates(self) -> tuple[str, ...]:
        """Gate checks not yet passed (block oracle use)."""
        return tuple(r.spec.id for r in self.gate_results if r.status is not CheckStatus.PASSED)

    def count(self, status: CheckStatus) -> int:
        return sum(1 for r in self.results if r.status is status)

    def summary(self) -> str:
        passed = self.count(CheckStatus.PASSED)
        lines = [
            f"oracle accepted: {self.accepted}",
            f"passed {passed}/{len(self.results)} checks; "
            f"pending gates: {', '.join(self.pending_gates) or 'none'}",
        ]
        for r in self.results:
            mark = "GATE" if r.spec.gate else "    "
            lines.append(f"  [{mark}] {r.spec.id:<3} {r.status.value:<16} {r.spec.description}")
        return "\n".join(lines)


def build_acceptance_report() -> AcceptanceReport:
    """Build the Phase 4A acceptance report (oracle is not yet accepted)."""
    return AcceptanceReport(results=phase_4a_results())


__all__ = [
    "ALL_CHECKS",
    "U_CHECKS",
    "V_CHECKS",
    "AcceptanceReport",
    "CheckResult",
    "CheckSpec",
    "CheckStatus",
    "build_acceptance_report",
    "phase_4a_results",
    "run_leakage_invariant",
    "spec",
]
