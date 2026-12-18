import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location(
    "audit_release", ROOT / "scripts" / "audit_release.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_independent_csv_replay_checks_all_models_and_both_scopes():
    summary = audit.verify_scores(ROOT)
    assert len(summary) == 8
    assert summary["large", "primary"]["inspections"] == 72
    assert summary["large", "primary"]["group_count"] == 8
    assert summary["large", "primary"]["effect_pp"] == pytest.approx(-0.0323, abs=0.00005)


def test_checksums_reject_edits_and_path_escape(tmp_path):
    p = tmp_path / "x"
    p.write_text("original")
    filename = tmp_path / "SHA256SUMS"
    filename.write_text(audit.sha(p) + "  x\n")
    assert audit.check_package(tmp_path) == 1
    p.write_text("other")
    with pytest.raises(ValueError):
        audit.check_package(tmp_path)
    filename.write_text(audit.sha(p) + "  ../example\n")
    with pytest.raises(ValueError):
        audit.check_package(tmp_path)
