import pytest

from aura_proto.lab.analysis import evaluate
from aura_proto.lab.policy import GainPolicy
from aura_proto.lab.portable import Portable
from aura_proto.lab.runtime import execute
from aura_proto.lab.stopping import flexible
from tests.lab.test_analysis import cases


def test_flexible_uses_same_count_baseline_in_each_batch():
    rows = evaluate(cases())["rows"]
    for r in rows:
        r["estimated_gain_pp"] = 1 if r["column"] == "f0" and r["source"] == 23 else 0
    item = flexible(rows, 0.5)
    assert item["inspections"] == 2
    assert item["calls"] == (16 + 2) * 3
    assert item["effect_pp"] == pytest.approx(0.75)
    for r in rows:
        r["estimated_gain_pp"] = -1
    empty = flexible(rows, 0.25)
    assert empty["inspections"] == 0
    assert empty["effect_pp"] == pytest.approx(0)
    assert empty["vs_schema_pp"] == pytest.approx(0)


def test_actual_stopping_does_not_request_any_profile_with_negative_estimates():
    policy = GainPolicy(-1, {}, ("t",), "gain")

    def never(col):
        raise AssertionError("An unapproved column was read")

    tasks = [(f"x{i}", "transform") for i in range(8)]
    out = execute(tasks, "lr", 0.25, policy, Portable({}), never, positive_only=True)
    assert out["inspections"] == 0 and out["capacity"] == 2
    assert out["positive_only"] is True
