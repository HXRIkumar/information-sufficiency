from copy import deepcopy

import pytest

from aura_proto.lab.external_analysis import assign, leave_one, recipes, single_scores
from aura_proto.lab.policy import GainPolicy
from tests.lab.test_analysis import cases


def batch():
    original = cases()
    rows = [r for r in original if r["source"] == original[0]["source"] and r["model"] == "lr"]
    for r in rows:
        r["partition"] = "external"
    return rows


def test_plan_ranks_are_fixed_in_the_absence_of_external_scores():
    rows = batch()
    router = GainPolicy(0, {}, ("dev",), "gain")
    anything = deepcopy(rows)
    for row in anything:
        for k in ("ba", "f1", "summary"):
            del row[k]
    assign(rows, router, router)
    assign(anything, router, router)
    assert len(rows) == 4
    assert [r["rank"] for r in rows] == [r["rank"] for r in anything]
    for key in ("gain", "flag", "confidence"):
        assert sorted(r["rank"][key] for r in rows) == [1, 2, 3, 4]
    assert all(r["rank"]["gain"] == r["rank"]["flag"] for r in rows)
    router = GainPolicy(0, {}, (rows[0]["group"],), "gain")
    with pytest.raises(ValueError):
        assign(rows, router, None)


def test_external_utility_uses_all_subsets_and_cross_batch_is_rejected():
    rows = batch()
    router = GainPolicy(0, {}, ("dev",), "gain")
    assign(rows, router, None)
    plans = recipes(rows, {})
    s = single_scores(rows, plans)
    assert s["random"]["balanced_accuracy"] == pytest.approx(0.695)
    assert s["default"]["balanced_accuracy"] == pytest.approx(0.7)
    assert s["hindsight"]["balanced_accuracy"] == pytest.approx(0.71)
    assert "flag" not in s
    rows[-1]["fold"] = 1
    with pytest.raises(ValueError):
        assign(rows, router, None)


def test_leave_one_guard():
    assert leave_one({"A": 2.0, "B": -3.0, "C": 3.0}) == pytest.approx([-0.5, 2.5])
