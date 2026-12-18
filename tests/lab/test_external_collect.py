from pathlib import Path

from aura_proto.lab.agent import Choice
from aura_proto.lab.data import folds
from aura_proto.lab.external_collect import paired, verify_input
from aura_proto.lab.runtime import prepare_csv
from tests.lab.test_runtime import csvfile


class FixedAgent:
    def ask(self, req, profile=None):
        return Choice(req.actions[0], (1.0, 0.0, 0.0), 1.0, 0, 0)


def test_holdout_uses_every_requested_view_and_both_classifiers():
    table, _, tasks, _ = prepare_csv(csvfile(), "target", {})
    part = next(folds(table.x, table.y))
    cases = paired(table, part, tasks, FixedAgent())
    assert len(cases) == 2 * len(tasks)
    for c in cases.values():
        assert "profile" in c and "target" not in c
        assert c["schema"] == c["summary"]
        assert c["request"].keys() == {"task", "model", "tag"}


def test_input_fingerprint_includes_only_pilot_state():
    json_root = Path(__file__).parents[2] / "results"
    assert len(verify_input(json_root)) == 64
