"""Catalogue extension. The extra flag has an explicit marginal information cost."""

import itertools

import pytest

from aura_proto.lab.metadata import flag, hindsight, lookup, with_flag


def test_flag_is_task_specific_and_suppressed_is_zero():
    assert not flag("encoding", {"distinct_band": "2", "missing_pct": 100})
    assert flag("encoding", {"distinct_band": "3-8"})
    assert not flag("imputation", {"missing_pct": 5})
    assert flag("imputation", {"missing_pct": 10})
    assert not flag("encoding", {"status": "insufficient_observations"})
    with pytest.raises(ValueError):
        flag("transform", {})
    with pytest.raises(ValueError):
        flag("encoding", {})


def test_catalogue_ranking_cannot_receive_other_payload_fields():
    row = {
        "id": "not-a-feature",
        "schema": {
            "action": "one_hot",
            "probabilities": [0.6, 0.3, 0.1],
            "agreement": 2 / 3,
            "calls": 3,
            "tokens": 321,
        },
        "request": {"task": "encoding", "model": "lr", "tag": "unknown"},
        "task": "encoding",
        "profile": {"distinct_band": "9-32", "secret": "not-a-feature"},
    }
    old = with_flag(row, False).features()
    new = with_flag(row, True).features()
    assert "not-a-feature" not in repr(new)
    assert new.items() - old.items() == {("catalogue_encoding_lr", 1.0)}
    assert not old.items() - new.items()


def test_reference_matches_enumeration_and_refining_cannot_hurt():
    ps = [2.0, -4.0, 1.0, 3.0]
    combined = hindsight([0, 0, 0, 0], ps, 2)
    coarse = hindsight([0, 0, 1, 1], ps, 2)
    individual = hindsight([0, 1, 2, 3], ps, 2)
    assert combined == 0.0
    assert coarse == pytest.approx((4 - sum(ps) / 2) / 4)
    assert combined <= coarse <= individual
    assert individual == pytest.approx(
        (max(map(sum, itertools.combinations(ps, 2))) - sum(ps) / 2) / 4
    )
    assert hindsight([0, 1, 2, 3], ps, 0) == 0.0
    with pytest.raises(ValueError):
        hindsight([1], ps, 2)


def test_pipeline_lookup_respects_recorded_column_order():
    batch = {
        "columns": ["b", "a"],
        "plans": [
            {"actions": ["one_hot", "frequency"], "balanced_accuracy": 0.7, "multiplicity": 2}
        ],
    }
    assert lookup(batch, {"a": "frequency", "b": "one_hot"}) == 0.7
    with pytest.raises(ValueError):
        lookup(batch, {"a": "frequency", "b": "ordinal"})
    with pytest.raises(ValueError):
        lookup(batch, {"a": "frequency", "b": "one_hot", "z": "ordinal"})
