import copy

import pytest

from aura_proto.lab.analysis import evaluate
from aura_proto.lab.evidence import Request
from aura_proto.lab.selective import (
    bound,
    fit_screen,
    minimum_mean,
    screen,
    summarize_screen,
    transfer,
)
from tests.lab.test_analysis import cases


def test_exchangeable_ceiling_cannot_distinguish_identical_requests():
    study = evaluate(cases())
    result = bound(study["rows"])
    assert result["context_pp"] == pytest.approx(1.5)
    assert result["individual_pp"] == pytest.approx(1.5)
    for r in study["rows"]:
        r["request"]["tag"] = "unknown"
    merged = bound(study["rows"])
    assert merged["context_pp"] == pytest.approx(0)
    assert merged["individual_pp"] == pytest.approx(1.5)
    assert merged["indistinguishable_batches"] == 4


def test_stability_and_abstention_require_distinct_development_groups():
    assert minimum_mean([2, 1, -1]) == pytest.approx(0)
    assert minimum_mean([3, -1, 2]) == pytest.approx(0.5)
    train = [r for r in cases() if r["partition"] == "development"]
    req = Request("encoding", "lr", "ordered")
    for row in train:
        row["ba"]["ordinal"] = 0.72
    gate = fit_screen(train)
    assert screen(gate, req, "ordinal", True)["abstain"]
    assert screen(gate, req, "one_hot", True)["action"] == "one_hot"
    extra = copy.deepcopy(train[0])
    extra["group"] = "new"
    gate = fit_screen([*train, extra])
    item = screen(gate, req, "ordinal", True)
    assert not item["abstain"] and item["groups"] == 3
    assert screen(gate, req, "ordinal", False)["abstain"]
    with pytest.raises(ValueError, match="development"):
        fit_screen(cases())
    with pytest.raises(ValueError):
        screen(gate, req, "drop", True)


def test_transfer_diagonal_and_utility_includes_all_fallbacks():
    study = evaluate(cases())
    out = transfer(study, study["policy"])
    assert out["effect_pp"] == pytest.approx(1.5)
    observed = summarize_screen(study["rows"], {})
    assert observed["abstentions"] == 4
    assert observed["balanced_accuracy"] == pytest.approx(0.7)
    assert observed["coverage"] == pytest.approx(0.75)
    assert observed["inspections"] == 4
