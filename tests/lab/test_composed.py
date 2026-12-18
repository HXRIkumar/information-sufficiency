from collections import Counter

import pytest

from aura_proto.lab.composed import Recorded, allocations, combine, score_plans
from aura_proto.lab.evidence import Request
from tests.lab.test_analysis import cases


def test_exact_uniform_over_subsets_preserves_identical_plan_multiplicity():
    rows = cases()[:4]
    for r in rows[1:]:
        r["summary"] = r["schema"]
    result = allocations(rows, 0.25)
    default = ("one_hot",) * 4
    switched = ("ordinal", *default[1:])
    assert result == Counter({default: 3, switched: 1})
    assert allocations(rows, 0) == {default: 1}
    assert allocations(rows, 1) == {switched: 1}

    def score(choices):
        return {"balanced_accuracy": 0.9 if choices == switched else 0.5, "macro_f1": 0.7}

    scores, reference, details = score_plans(result, score)
    assert scores["balanced_accuracy"] == pytest.approx(0.6)
    assert reference["balanced_accuracy"] == 0.9
    assert sum(r["multiplicity"] for r in details) == 4


def test_combination_weights_sources_inside_groups():
    rows = []
    for group, source, effect in [("g1", 1, 0.1), ("g1", 2, 0.3), ("g2", 3, 0.0)]:
        rows.append(
            {
                "group": group,
                "source": source,
                "policies": {
                    "gain": {"balanced_accuracy": 0.5 + effect, "macro_f1": 0.4},
                    "random": {"balanced_accuracy": 0.5, "macro_f1": 0.4},
                    "default": {"balanced_accuracy": 0.5, "macro_f1": 0.4},
                },
            }
        )
    out = combine(rows)
    assert out["effect_pp"] == pytest.approx(10)
    assert out["groups"]["g1"] == pytest.approx(20)


def test_lookup_rejects_ambiguous_or_unobserved_choices():
    data = cases()[:4]
    rec = Recorded(data)
    req = Request(**data[0]["request"])
    assert rec.ask(req).action == "one_hot"
    assert rec.ask(req, data[0]["profile"]).action == "ordinal"
    with pytest.raises(ValueError, match="recorded"):
        rec.ask(req, {"distinct_band": "129+"})
    data[2]["schema"] = data[2]["summary"]
    with pytest.raises(ValueError, match="Conflicting"):
        Recorded(data)
