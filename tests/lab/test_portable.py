import json
from copy import deepcopy

import pytest

from aura_proto.lab.evidence import Request
from aura_proto.lab.portable import Portable, fit_portable, portable_study
from tests.lab.test_analysis import cases


def test_portable_fit_uses_no_llm_answers_or_eval_scores():
    rows = cases()
    train = [r for r in rows if r["partition"] == "development"]
    for r in train:
        del r["schema"], r["summary"]
    model = fit_portable(train)
    again = Portable(json.loads(json.dumps(model.weights)))
    req = Request("encoding", "lr", "ordered")
    assert model.ask(req) == again.ask(req)
    assert model.ask(req).calls == 0
    with pytest.raises(ValueError):
        fit_portable(rows)


def test_portable_choices_invariant_to_all_evaluation_targets():
    left = cases()
    right = cases(1)
    alternates = [deepcopy(r) for r in left if r["source"] == 29]
    for r in alternates:
        r["source"] = 305
        r["group"] = "other"
        r["id"] = "x" + r["id"]
    a = portable_study(left + alternates, "primary")
    b = portable_study(right + alternates, "primary")
    assert a["policy"] == b["policy"]
    assert [r["schema"] for r in a["rows"]] == [r["schema"] for r in b["rows"]]
