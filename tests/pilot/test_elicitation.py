"""Tests for E2 self-consistency capture + sampling primitives (Phase 5B, offline)."""

from __future__ import annotations

import math

import pytest

from aura_proto.agents.interface import RecordedAdapter, parse_response
from aura_proto.pilot.elicitation import (
    UNPARSED,
    SupportsSampling,
    draw_samples,
    sample_labels,
    self_consistency,
)
from aura_proto.pilot.testing import StubAdapter

_AT = ("a", "b", "c")


def test_self_consistency_all_same_is_zero_dispersion() -> None:
    d = self_consistency(["a", "a", "a", "a"])
    assert d.k == 4
    assert d.n_parsed == 4
    assert d.modal_decision == "a"
    assert d.agreement_fraction == 1.0
    assert d.entropy == 0.0
    assert d.normalized_entropy == 0.0


def test_self_consistency_split_exact_values() -> None:
    d = self_consistency(["a", "a", "a", "a", "a", "a", "b", "b"])  # 6/2 over k=8
    assert d.agreement_fraction == pytest.approx(0.75)
    expected_h = -(0.75 * math.log(0.75) + 0.25 * math.log(0.25))
    assert d.entropy == pytest.approx(expected_h)
    assert d.normalized_entropy == pytest.approx(expected_h / math.log(8))
    assert d.distribution == (("a", 6), ("b", 2))


def test_self_consistency_uniform_is_max_normalized_entropy() -> None:
    d = self_consistency(["a", "b", "c", "d"])  # 4 distinct over 4 draws
    assert d.agreement_fraction == pytest.approx(0.25)
    assert d.normalized_entropy == pytest.approx(1.0)


def test_self_consistency_single_draw_is_zero_normalized() -> None:
    d = self_consistency(["a"])
    assert d.agreement_fraction == 1.0
    assert d.normalized_entropy == 0.0


def test_self_consistency_empty() -> None:
    d = self_consistency([])
    assert d.k == 0 and d.n_parsed == 0 and d.modal_decision is None
    assert d.agreement_fraction == 0.0 and d.normalized_entropy == 0.0


def test_self_consistency_counts_unparsed_separately() -> None:
    d = self_consistency(["a", "a", UNPARSED, None])  # 2 parsed, 2 unparsed
    assert d.n_parsed == 2
    assert d.n_unparsed == 2
    assert d.agreement_fraction == 1.0  # over the parsed draws only
    assert d.modal_decision == "a"


def test_sample_labels_maps_unparsed_to_sentinel() -> None:
    samples = [parse_response('{"decision": "a"}', _AT), parse_response("no idea", _AT)]
    assert sample_labels(samples) == ["a", UNPARSED]


def test_stub_supports_sampling_protocol_but_recorded_does_not() -> None:
    assert isinstance(StubAdapter(), SupportsSampling)
    assert not isinstance(RecordedAdapter("{}"), SupportsSampling)


def test_draw_samples_zero_k_returns_empty() -> None:
    assert draw_samples(StubAdapter(), "p", _AT, k=0, render_seed=0) == []


def test_draw_samples_fallback_repeats_decide_for_non_sampling_adapter() -> None:
    adapter = RecordedAdapter('{"decision": "a", "confidence": 0.5}')
    results = draw_samples(adapter, "p", _AT, k=3, render_seed=1)
    assert len(results) == 3
    assert all(r.decision_label == "a" for r in results)  # deterministic adapter → identical


def test_draw_samples_uses_sequence_for_stub() -> None:
    stub = StubAdapter(sample_sequence=("a", "b", "a"))
    labels = [r.decision_label for r in draw_samples(stub, "p", _AT, k=5, render_seed=0)]
    assert labels == ["a", "b", "a", "a", "b"]  # cycled to k


def test_draw_samples_seeded_distribution_is_deterministic() -> None:
    stub = StubAdapter(sample_distribution={"a": 1.0, "b": 1.0})
    a = [r.decision_label for r in draw_samples(stub, "p", _AT, k=20, render_seed=7)]
    b = [r.decision_label for r in draw_samples(stub, "p", _AT, k=20, render_seed=7)]
    assert a == b  # same render_seed ⇒ identical draws
    assert set(a) <= {"a", "b"}
