from dataclasses import replace

import pytest

from aura_proto.lab.agent import Choice
from aura_proto.lab.evidence import Request
from aura_proto.lab.policy import Context, DecisionSession, Example, GainPolicy, select


def point(i, tag="ordered", task="encoding"):
    r = Request(task, "lr", tag)
    return Context(str(i), r, Choice(r.actions[0], (0.6, 0.3, 0.1), 1.0, 3, 441))


def test_router_learns_from_development_only_and_does_not_need_summary():
    examples = [Example(point(i), str(i), "development", 1.5) for i in range(4)]
    examples += [Example(point(20 + i, "binary"), str(i), "development", -0.5) for i in range(4)]
    policy = GainPolicy.fit(examples)
    batch = [point("q" + str(j), "binary") for j in range(3)] + [point("z")]
    scores = policy.predict(batch)
    assert select(batch, scores, 0.25) == {"z"}
    assert select(batch, scores, 0.0) == set()
    with pytest.raises(ValueError, match="development"):
        GainPolicy.fit(examples + [replace(examples[0], partition="evaluation")])
    with pytest.raises(ValueError):
        select(batch, scores, 1.1)


def test_budget_is_enforced_before_any_feature_access():
    ctx = [point(str(i)) for i in range(8)]
    log = []
    session = DecisionSession(ctx, list(range(8)), 0.25)
    assert session.selected == {"6", "7"}
    with pytest.raises(PermissionError):
        session.inspect("4", lambda: log.append("bad"))
    assert not log
    assert session.inspect("7", lambda: log.append("ok") or 42) == 42
    with pytest.raises(PermissionError):
        session.inspect("7", lambda: log.append("bad"))
    assert log == ["ok"]
    assert session.remaining == 1
