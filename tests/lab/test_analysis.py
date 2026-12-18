from dataclasses import asdict

import pytest

from aura_proto.lab.agent import Choice
from aura_proto.lab.analysis import compare, evaluate
from aura_proto.lab.data import catalog
from aura_proto.lab.evidence import Request


def cases(start=0):
    rows = []
    for source in (31, 29, 23, 27):
        spec = catalog()[source]
        for model in ("lr", "hgb"):
            for i in range(4):
                req = Request("encoding", model, "ordered" if i == 0 else "binary")
                prior = Choice("one_hot", (0.8, 0.1, 0.1), 1, 3, 90)
                after = Choice("ordinal", (0.1, 0.8, 0.1), 1, 3, 150)
                delta = 0.04 if i == 0 else -0.04
                if spec.partition == "evaluation" and start:
                    delta = -delta
                rows.append(
                    {
                        "id": f"{source}.0.{i}.{model}",
                        "source": source,
                        "group": spec.group,
                        "partition": spec.partition,
                        "fold": 0,
                        "column": "f" + str(i),
                        "model": model,
                        "task": req.task,
                        "request": req.payload(),
                        "schema": asdict(prior),
                        "summary": asdict(after),
                        "profile": {"distinct_band": "2"},
                        "ba": {"one_hot": 0.7, "ordinal": 0.7 + delta, "frequency": 0.5},
                        "f1": {"one_hot": 0.7, "ordinal": 0.7 + delta, "frequency": 0.5},
                    }
                )
    return rows


def test_evaluation_scores_cannot_train_or_rank_actions():
    a = evaluate(cases())
    b = evaluate(cases(1))
    assert a["policy"] == b["policy"]
    for old, new in zip(a["rows"], b["rows"], strict=True):
        assert old["rank"] == new["rank"]
    report = compare(a["rows"], 0.25)
    assert report["policies"]["gain"]["balanced_accuracy"] == pytest.approx(0.71)
    assert report["policies"]["random"]["balanced_accuracy"] == pytest.approx(0.695)
    assert report["policies"]["gain"]["inspections"] == 4
    assert report["policies"]["gain"]["tokens"] == 16 * 90 + 4 * 150
    assert report["effect_pp"] == pytest.approx(1.5)
    assert len(report["groups"]) == 2
    assert compare(a["rows"], 0.0)["effect_pp"] == pytest.approx(0)
    assert compare(a["rows"], 1.0)["effect_pp"] == pytest.approx(0)
