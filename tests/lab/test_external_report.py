"""Check the shipped UCI evidence, without fitting a model or opening raw data."""

import copy
from pathlib import Path

import pytest

from aura_proto.lab.experiment import read
from aura_proto.lab.external_compose import load_state, prepare, sources
from aura_proto.lab.external_data import registry
from aura_proto.lab.external_report import verify_batch

RESULTS = Path(__file__).parents[2] / "results"
FOLDER = RESULTS / "external"


@pytest.fixture(scope="module")
def sample():
    token, studies, flags = load_state(RESULTS)
    spec = registry()[46]
    scores, agents, inputs = sources(FOLDER, spec, token)
    entry = read(FOLDER / "batches" / "46.json")
    assert entry["inputs"] == inputs
    cases = prepare(spec, scores, agents, studies, flags)
    return entry["results"], cases


def test_recover_all_rankings_and_fallbacks(sample):
    items, cases = sample
    assert len(items) == len(cases) == 24
    for item in items:
        rows, plans = cases[item["fold"], item["model"], item["agent"]]
        verified = verify_batch(item, rows, plans)
        assert verified["default"]["balanced_accuracy"] == pytest.approx(
            item["policies"]["default"]["balanced_accuracy"]
        )


@pytest.mark.parametrize("edit", ("counts", "rank", "cost", "score", "actions"))
def test_inconsistent_replay_is_rejected(sample, edit):
    items, cases = sample
    item = copy.deepcopy(items[0])
    rows, plans = cases[item["fold"], item["model"], item["agent"]]
    if edit == "counts":
        item["plans"][0]["multiplicity"] += 1
    elif edit == "rank":
        item["selected"] = []
    elif edit == "cost":
        item["cost"]["input_tokens"] += 1
    elif edit == "score":
        item["policies"]["random"]["macro_f1"] -= 0.002
    else:
        item["actions"]["gain"][0] = "unknown"
    with pytest.raises(ValueError):
        verify_batch(item, rows, plans)
