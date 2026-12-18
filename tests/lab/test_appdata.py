import pytest

from aura_proto.lab.analysis import evaluate
from aura_proto.lab.appdata import inspect_release, supplement
from aura_proto.lab.bundle import build_report, export
from aura_proto.lab.experiment import save
from aura_proto.lab.web import html
from tests.lab.test_analysis import cases


def test_unlinked_results_cannot_appear_in_workbench(tmp_path):
    original = build_report({"large": {"primary": evaluate(cases())}})
    folder = tmp_path / "pilot"
    export(original, folder)
    partial = supplement(folder)
    assert partial["protocol"] == original["protocol"]
    save(tmp_path / "diagnostics" / "audit.json", {"study": "wrong", "studies": {}})
    with pytest.raises(ValueError, match="match"):
        supplement(folder)
    with pytest.raises(ValueError):
        inspect_release(tmp_path)


def test_offline_document_has_no_active_connection_and_escapes_script_data():
    hostile = "</script><img src=dummy>"
    page = html({"data": hostile})
    assert hostile not in page
    assert '"token":""' in page
    assert "__AURA_" not in page
