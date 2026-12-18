import pytest

from aura_proto.lab.sufficiency import assess, persistence


def test_empty_intersection_can_require_three_items_even_if_pairs_overlap():
    # Each pair agrees on an acceptable action. All three cannot agree together.
    costs = [
        {"a": 0.0, "b": 0.0, "c": 1.0},
        {"a": 1.0, "b": 0.0, "c": 0.0},
        {"a": 0.0, "b": 1.0, "c": 0.0},
    ]
    for i in range(3):
        assert assess(costs[:i] + costs[i + 1 :], 0.5)["misses"] == 0
    result = assess(costs, 0.5)
    assert result == {"misses": 1, "total_pp": 1.0, "worst_pp": 1.0}
    assert assess(costs, 1.0)["misses"] == 0


def test_worst_member_and_sum_are_different_criteria():
    costs = [{"a": 0, "b": 1.0, "c": 0.6}, {"a": 0.9, "b": 0.0, "c": 0.6}]
    assert assess(costs, 0.5) == {"misses": 1, "total_pp": 0.9, "worst_pp": 0.6}
    assert assess(costs, 0.6)["misses"] == 0
    with pytest.raises(ValueError):
        assess([{"a": 0, "b": 1, "c": 2}, {"a": 0, "d": 2, "c": 1}], 0)
    with pytest.raises(ValueError):
        assess([{"a": 0, "b": float("nan"), "c": 1}], 0.5)


def test_repeated_folds_require_a_persistent_counterexample_per_action():
    costs = [{"a": 0.0, "b": 1.0, "c": 0.8}, {"a": 1.2, "b": 0.0, "c": 0.9}]
    assert persistence([costs, costs, costs]) == pytest.approx(0.9)
    assert persistence([costs, costs, costs[::-1]]) == pytest.approx(0.0)
    with pytest.raises(ValueError):
        persistence([costs, costs])
