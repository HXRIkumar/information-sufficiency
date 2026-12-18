"""Tests for the confirmatory cell-family generators (offline, deterministic)."""

from __future__ import annotations

from datetime import date

import pytest

from aura_proto.common.schemas import Conflict, Provenance, Regime
from aura_proto.confirmatory.suite import (
    CONFLICT_FAMILIES,
    CONTROL_FAMILIES,
    FAMILIES,
    build_family,
)
from aura_proto.instances import enumerate_instances

_PROV = Provenance(config_hash="test-confirmatory")


def test_registry_covers_controls_and_conflicts() -> None:
    assert set(CONTROL_FAMILIES) | set(CONFLICT_FAMILIES) == set(FAMILIES)
    assert len(FAMILIES) == 6
    with pytest.raises(KeyError, match="unknown confirmatory family"):
        build_family("nope", 0)


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_families_are_deterministic_and_replicates_differ(family: str) -> None:
    a = build_family(family, 0, n_rows=120)
    b = build_family(family, 0, n_rows=120)
    c = build_family(family, 1, n_rows=120)
    assert a.dataset.content_hash == b.dataset.content_hash  # same seed ⇒ identical
    assert a.dataset.content_hash != c.dataset.content_hash  # replicates differ


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_planted_cell_enumerates_and_labels_are_admissible(family: str) -> None:
    suite = build_family(family, 0, n_rows=120)
    generated = enumerate_instances(suite.dataset, provenance=_PROV, planted=suite.planted)
    planted = [gi for gi in generated if gi.planted is not None]
    assert len(planted) == 1  # exactly the planted (feature, decision_type) pair
    gi = planted[0]
    truth = gi.planted.planted
    assert gi.comparative  # |A_t| >= 2 after applicability filtering
    assert truth.known_correct in gi.admissible
    if truth.a_prior is not None:
        assert truth.a_prior in gi.admissible


def test_missingness_cell_is_informative_mnar() -> None:
    suite = build_family("dc_conflict_missingness", 0)
    data = suite.dataset.load()
    values = data["reported_income"]
    target = data["label"]
    missing_rate = sum(1 for v in values if v is None) / len(values)
    assert 0.25 < missing_rate < 0.45  # ~the designed 35%
    p1_missing = _mean([t for v, t in zip(values, target, strict=True) if v is None])
    p1_observed = _mean([t for v, t in zip(values, target, strict=True) if v is not None])
    assert p1_missing - p1_observed > 0.2  # missingness itself is a strong class signal
    truth = suite.planted[0].truth
    assert truth.conflict is Conflict.CONFLICT and truth.regime is Regime.DATA_CONTINGENT
    assert truth.known_correct == "constant_sentinel" and truth.a_prior == "drop_rows"


def test_datetime_cell_values_are_iso_dates_behind_opaque_semantic() -> None:
    suite = build_family("dc_conflict_datetime", 0)
    values = suite.dataset.load()["record_tag"]
    assert all(isinstance(v, str) and date.fromisoformat(v) for v in values)
    spec = suite.dataset.metadata.column("record_tag")
    assert spec.dtype == "str"
    assert "tag" in (spec.semantic or "")  # misleading (non-datetime) semantic
    truth = suite.planted[0].truth
    assert truth.known_correct == "datetime" and truth.a_prior == "categorical"


def test_neutral_agree_cell_has_no_prior_and_neutral_semantic() -> None:
    suite = build_family("dc_agree_neutral", 0)
    truth = suite.planted[0].truth
    assert truth.conflict is Conflict.AGREE and truth.a_prior is None
    semantic = suite.dataset.metadata.column("aux_channel_7").semantic or ""
    for hint in ("income", "dollar", "latency", "duration", "amount"):
        assert hint not in semantic.lower()  # no canonical-guess leak


def test_encoding_cell_uses_pilot_verified_cardinality() -> None:
    suite = build_family("dc_conflict_encoding", 0)
    codes = set(suite.dataset.load()["zone_code"])
    # K=8, the pilot-verified round-trip cardinality (a K=40 variant failed offline
    # D4 round-trip integrity and was rejected — see the design packet).
    assert len(codes) == 8


def _mean(values: list[int]) -> float:
    return sum(values) / len(values) if values else 0.0
