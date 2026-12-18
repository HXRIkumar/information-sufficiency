from itertools import permutations
from statistics import fmean

import pytest

from aura_proto.lab.partition import expectation
from aura_proto.lab.sufficiency import assess


def test_preserves_finite_population_expectation_without_replacement():
    rows = [
        {"a": 0.0, "b": 0.6, "c": 0.9},
        {"a": 0.6, "b": 0.0, "c": 0.8},
        {"a": 0.1, "b": 1.0, "c": 0.0},
        {"a": 1.3, "b": 0.0, "c": 1.0},
        {"a": 0.2, "b": 0.0, "c": 0.5},
    ]
    s = expectation(rows, [2, 1, 2], 0.5)
    for key in ("misses", "total_pp"):
        actual = fmean(
            sum(assess(cell, 0.5)[key] for cell in (p[:2], p[2:3], p[3:]))
            for p in permutations(rows)
        )
        assert s[key] == pytest.approx(actual)
    assert expectation(rows, [1] * 5, 0.5)["misses"] == 0
    assert expectation(rows, [5], 0.5)["misses"] == assess(rows, 0.5)["misses"]
    with pytest.raises(ValueError):
        expectation(rows, [3, 1, 0], 0.5)
