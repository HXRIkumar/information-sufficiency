import csv

import pytest

from aura_proto.lab.analysis import evaluate
from aura_proto.lab.bundle import build_report, export, verify_folder
from tests.lab.test_analysis import cases


def test_exports_reproduce_effect_and_detect_corruption(tmp_path):
    report = build_report({"small": {"primary": evaluate(cases())}})
    assert report["studies"]["small"]["primary"]["primary"]["effect_pp"] == pytest.approx(1.5)
    export(report, tmp_path)
    verify_folder(tmp_path)
    with (tmp_path / "actions.csv").open() as inp:
        data = list(csv.DictReader(inp))
    assert len(data) == 16
    assert sum(int(r["inspected"]) for r in data) == 4
    (tmp_path / "actions.csv").write_text("changed")
    with pytest.raises(ValueError):
        verify_folder(tmp_path)
