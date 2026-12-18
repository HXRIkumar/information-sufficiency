"""Independence guard (Roadmap A3 / Methodology v1 sec.11-12).

Enforces the project's load-bearing invariant in CI: the *truth side* (the
``oracle`` and ``labeling`` packages) must never depend on the *measurement
side* (the ``agents`` package). If a forbidden import path is introduced, this
test fails. In Sprint 0 the relevant packages are placeholders, so the guard
passes trivially — but the enforcement exists from the first commit.
"""

from __future__ import annotations

import ast
from pathlib import Path

# The separation is bidirectional: the truth side must not import the measurement
# (agent) side, AND the measurement side must not import the truth side. The
# confirmatory suite/D4 package constructs planted truth and runs the oracle, so it
# is truth-side: it must never import the agent or pilot (measurement) packages.
TRUTH_PACKAGES = ("oracle", "labeling", "confirmatory")
FORBIDDEN_FOR_TRUTH = ("aura_proto.agents", "agents", "aura_proto.pilot", "pilot")
MEASUREMENT_PACKAGES = ("agents",)
FORBIDDEN_FOR_MEASUREMENT = (
    "aura_proto.oracle",
    "oracle",
    "aura_proto.labeling",
    "labeling",
)
# The pilot package (Phase 5B) is also measurement-side. Its elicitation path must
# not import the truth side, and even its E3 oracle–agent *join* reads oracle/label
# records only as data — via the record *types* in ``aura_proto.common.schemas`` —
# so it must never import the ``oracle`` or ``labeling`` packages themselves.
PILOT_PACKAGES = ("pilot",)

_PKG_ROOT = Path(__file__).resolve().parents[1] / "src" / "aura_proto"


def _imported_modules(source: str) -> set[str]:
    tree = ast.parse(source)
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
    return names


def _violations(packages: tuple[str, ...], forbidden_prefixes: tuple[str, ...]) -> list[str]:
    found: list[str] = []
    for pkg in packages:
        pkg_dir = _PKG_ROOT / pkg
        if not pkg_dir.is_dir():
            continue
        for py_file in pkg_dir.rglob("*.py"):
            imports = _imported_modules(py_file.read_text(encoding="utf-8"))
            for imp in imports:
                if any(imp == p or imp.startswith(p + ".") for p in forbidden_prefixes):
                    found.append(f"{py_file.relative_to(_PKG_ROOT)} imports {imp}")
    return found


def test_truth_packages_exist() -> None:
    for pkg in TRUTH_PACKAGES:
        assert (_PKG_ROOT / pkg).is_dir(), f"missing truth package: {pkg}"


def test_truth_side_does_not_import_agents() -> None:
    violations = _violations(TRUTH_PACKAGES, FORBIDDEN_FOR_TRUTH)
    assert not violations, "Truth → measurement separation violated:\n" + "\n".join(violations)


def test_agents_do_not_import_truth_side() -> None:
    violations = _violations(MEASUREMENT_PACKAGES, FORBIDDEN_FOR_MEASUREMENT)
    assert not violations, "Measurement → truth separation violated:\n" + "\n".join(violations)


def test_pilot_does_not_import_truth_side() -> None:
    violations = _violations(PILOT_PACKAGES, FORBIDDEN_FOR_MEASUREMENT)
    assert not violations, (
        "Pilot → truth separation violated (the E3 join must read oracle/label "
        "records as data via common.schemas, not import the packages):\n" + "\n".join(violations)
    )
