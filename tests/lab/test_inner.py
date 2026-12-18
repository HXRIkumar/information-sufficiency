import numpy as np
import pandas as pd
import pytest

from aura_proto.lab.data import Table, catalog, folds
from aura_proto.lab.inner import choose, compare, train_table


def sample():
    x = pd.DataFrame(
        {
            "job": ["a", "b", "c"] * 40,
            "v": np.arange(120, dtype=float),
            "amount": [0.0, np.nan, 3.0, 4.0, -2.0] * 24,
        }
    )
    y = (x.v.to_numpy() % 4 < 2).astype(int)
    table = Table(catalog()[2], x, y, ("job",), len(y))
    return table, next(folds(x, y))


def test_ties_choose_the_first_action():
    assert (
        choose("imputation", {"mean": 0.75, "median": 0.75 - 1e-14, "indicator": 0.6}) == "median"
    )
    assert choose("encoding", {"one_hot": 0.5, "frequency": 0.75, "ordinal": 0.75}) == "ordinal"
    with pytest.raises(ValueError):
        choose("encoding", {"one_hot": 0.5, "frequency": np.nan, "ordinal": 0.75})


def test_supervised_search_only_receives_outer_training_partition():
    table, outer = sample()
    tasks = [("job", "encoding"), ("amount", "imputation"), ("v", "transform")]
    a = compare(table, outer, tasks, "lr")
    assert a["inner_fits"] == 3 * (1 + 2 * len(tasks))
    assert sum(d["n_test"] for d in a["folds"]) == len(outer.train)
    assert all(d["overlap"] == 0 for d in a["folds"])
    assert a["pipeline"]["n"] == len(outer.test)
    saved = train_table(table, outer)
    table.y[list(outer.test)] = 1 - table.y[list(outer.test)]
    table.x.loc[list(outer.test), "job"] = "new"
    assert saved.x.equals(train_table(table, outer).x)
    b = compare(table, outer, tasks, "lr")
    for key in ("choices", "folds", "inner_fits"):
        assert a[key] == b[key]


def test_guard_against_invalid_requests():
    table, outer = sample()
    with pytest.raises(ValueError):
        compare(table, outer, [("v", "transform"), ("v", "imputation")], "lr")
    with pytest.raises(ValueError):
        compare(table, outer, [("v", "encoding")], "lr")
