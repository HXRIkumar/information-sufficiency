import json

import pytest

from aura_proto.lab.policy import GainPolicy
from aura_proto.lab.portable import Portable
from aura_proto.lab.runtime import LLM, apply_csv, execute, prepare_csv
from tests.lab.test_decisions import FirstOnly
from tests.lab.test_scoring import fixture

ROUTER = GainPolicy(0.3, {}, ("dev",), "gain")


def csvfile():
    return "opaque_salary,segment,has_flag,age,target\n" + "".join(
        f"{i},untrusted-payload-{i % 7},{i % 2},{i + 30},{i % 3}\n" for i in range(120)
    )


def test_permit_controls_real_reads_and_derived_data():
    seen = []
    t, f = fixture()
    tasks = [("region", "encoding"), ("age", "imputation"), ("n", "transform")]

    def get(col):
        seen.append(col)
        return t.x[col].iloc[list(f.train)]

    result = execute(tasks, "lr", 1 / 3, ROUTER, LLM(FirstOnly()), get)
    assert len(seen) == result["inspections"] == 1
    assert result["calls"] == 12
    assert result["raw_cells_in_prompts"] == 0
    assert [v["column"] for v in result["decisions"] if v["profile"] is not None] == seen


def test_csv_never_returns_cell_values_or_uses_target_as_feature():
    raw = csvfile()
    report = apply_csv(raw, "target", "lr", 0.25, Portable({}), ROUTER)
    assert report["n_train"] + report["n_test"] == 120
    assert report["inspections"] == 1
    assert "untrusted-payload" not in json.dumps(report)
    assert report["pipeline"]["n"] == report["default"]["n"]
    assert {v["column"] for v in report["decisions"]} == {
        "opaque_salary",
        "segment",
        "has_flag",
        "age",
    }


@pytest.mark.parametrize("raw", ["x,x,target\n3,3,3", "tag,target\n3,3", "id,target\n3,4,5", ""])
def test_reject_ambiguous_csv(raw):
    with pytest.raises(ValueError):
        prepare_csv(raw, "target", {})


def test_csv_refusals_keep_the_same_population_and_charge_inspection_cost():
    from aura_proto.lab.agent import Choice

    class Alternate:
        def ask(self, req, profile=None):
            return Choice(req.actions[1], (0.05, 0.9, 0.05), 1, 3, 80)

    data = apply_csv(csvfile(), "target", "lr", 0.25, Alternate(), ROUTER, screen_table={})
    assert data["inspections"] == 1
    assert data["calls"] == 15
    assert data["abstentions"] == 4
    assert all(r["screen"]["abstain"] for r in data["decisions"])
    assert data["selective"] == data["default"]
    assert data["pipeline"]["n"] == data["selective"]["n"]


def test_csv_exact_copy_and_identifier_screening():
    raw = "record_id,x,copy,target\n" + "".join(
        f"{i},{i / 3},{i % 3},{i % 3}\n" for i in range(120)
    )
    with pytest.raises(ValueError, match="copy of the target"):
        prepare_csv(raw, "target", {})
    data = apply_csv(raw, "target", "lr", 0.25, Portable({}), ROUTER, {"copy": "ignore"})
    assert len(data["decisions"]) == 1
    assert data["skipped"][0]["column"] == "record_id"
    assert data["decisions"][0]["column"] == "x"


@pytest.mark.parametrize("tasks", [["age"], "not a dictionary", {"opaque_salary": 123}])
def test_task_overrides_must_be_a_mapping(tasks):
    with pytest.raises(ValueError):
        prepare_csv(csvfile(), "target", tasks)
