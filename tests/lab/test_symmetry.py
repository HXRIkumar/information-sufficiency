from itertools import combinations

import pytest

from aura_proto.lab.symmetry import references


def test_interaction_and_tied_inputs():
    # Only pair (0,1) improves. No individual gains can recover this interaction.
    values = {z: float(z == (0, 1)) for z in combinations(range(4), 2)}
    fixed = references([0] * 4, [1] * 4, 2, values)
    assert fixed["equal_cutoff"] == pytest.approx(1 / 6)
    assert fixed["uniform"] == fixed["context_best"]
    assert fixed["best"] == 1.0
    refined = references([0, 0, 1, 1], [2, 2, 1, 1], 2, values)
    assert refined["context_best"] == refined["equal_cutoff"] == 1
    assert refined["count_vectors"] == 3
    # Two high scorers are tied at cutoff. Each compatible subset has equal mass.
    within = references([0, 1, 1, 2], [3.0, 2.0, 2.0, 1.0], 2, values)
    assert within["equal_cutoff"] == within["context_best"] == 0.5


def test_invalid_partitions_rejected():
    with pytest.raises(ValueError):
        references([0, 0], [1.0, 2.0], 1, {(0,): 1.0, (1,): 0.0})
    with pytest.raises(ValueError):
        references([0, 0], [2.0, 2.0], 1, {(0,): 1.0})
    assert references(["x"], [1.0], 0, {(): 0.8})["context_best"] == 0.8
