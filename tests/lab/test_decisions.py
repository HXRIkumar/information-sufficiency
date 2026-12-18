import numpy as np
import pandas as pd
import pytest

from aura_proto.lab.agent import decide, render
from aura_proto.lab.evidence import Request, describe


class FirstOnly:
    name = "position-only"

    def vote(self, prompt):
        return ([0.8, 0.1, 0.1], len(prompt))


def test_rotation_neutralizes_constant_position_bias():
    req = Request("encoding", "hgb", "ordered")
    vote = decide(FirstOnly(), req)
    assert np.allclose(vote.probabilities, [1 / 3] * 3)
    assert vote.action == "one_hot"
    assert vote.calls == 3
    assert vote.agreement == pytest.approx(1 / 3)


def test_model_receives_only_expected_vocabulary():
    req = Request.from_header("survey_income\nArbitrary input 124", "imputation", "lr")
    profile = describe(req, pd.Series([110.25, 2456.0, 19.4, None] * 11))
    message = render(req, profile, 0)
    assert "amount" in message and "imputation" in message
    assert all(s not in message for s in ("Arbitrary", "2456", "income", "survey"))
    with pytest.raises(ValueError):
        render(req, {"free": "text"}, 0)
    with pytest.raises(ValueError):
        render(req, {"shape": "unknown instruction"}, 0)
