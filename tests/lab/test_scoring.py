import numpy as np
import pandas as pd
import pytest

from aura_proto.lab.data import Table, catalog, folds
from aura_proto.lab.scoring import Evaluator, encode


def fixture():
    rng = np.random.default_rng(110)
    x = pd.DataFrame(
        {
            "region": ["a", "b", "a", "c", None] * 40,
            "n": rng.standard_normal(200),
            "age": [1.0, np.nan, 3, 4, 5] * 40,
        }
    )
    y = (x.n.to_numpy() > 0).astype(int)
    t = Table(catalog()[31], x, y, ("region",), 200)
    return t, next(folds(x, y))


@pytest.mark.parametrize(
    "action",
    [
        "one_hot",
        "frequency",
        "ordinal",
        "median",
        "mean",
        "indicator",
        "rank",
        "standard",
        "signed_log",
    ],
)
def test_held_out_values_cannot_change_training_matrix(action):
    t, fold = fixture()
    col = "region" if action in ("one_hot", "frequency", "ordinal") else "age"
    series = t.x[col].copy()
    a, b = encode(series, fold, action)
    series.iloc[list(fold.test)] = "very rare value" if col == "region" else 1e7
    c, d = encode(series, fold, action)
    np.testing.assert_array_equal(a, c)
    assert len(d) == len(b) == len(fold.test)
    assert np.isfinite(c).all() and np.isfinite(d).all()


def test_all_actions_evaluate_identical_rows():
    t, fold = fixture()
    evaluator = Evaluator(t, fold)
    for model in ("lr", "hgb"):
        for action in ("one_hot", "ordinal", "frequency"):
            scores = evaluator.score("region", "encoding", action, model)
            assert scores["n"] == len(fold.test)
            assert 0 <= scores["balanced_accuracy"] <= 1
            assert 0 <= scores["macro_f1"] <= 1
    with pytest.raises(ValueError):
        evaluator.score("age", "imputation", "drop_rows", "lr")
