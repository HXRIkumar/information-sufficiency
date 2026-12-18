"""Tests for the scoring oracle (E-4): records, correctness, caching, separation."""

from __future__ import annotations

import random

from aura_proto.common.schemas import (
    Arm,
    DecisionType,
    IndeterminacyReason,
    InstanceRecord,
    OracleRecord,
    Provenance,
)
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.oracle.cache import OracleCache
from aura_proto.oracle.config import DownstreamConfig, OracleConfig
from aura_proto.oracle.core import Oracle
from aura_proto.oracle.scoring import ScoringOracle


def _prov() -> Provenance:
    return Provenance(config_hash="scoring-test")


def _discoverable() -> tuple[Dataset, InstanceRecord]:
    rng = random.Random(0)
    n = 90
    g = [rng.choice(["A", "B", "C"]) for _ in range(n)]
    y = [1 if gi == "B" else 0 for gi in g]
    meta = DatasetMetadata(
        dataset_id="disc",
        name="disc",
        arm=Arm.SYNTHETIC,
        n_rows=n,
        target="y",
        columns=(
            ColumnSpec(name="g", dtype="str", logical_type="categorical"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )
    ds = Dataset(meta, InMemorySource({"g": tuple(g), "y": tuple(y)}))
    inst = InstanceRecord(
        provenance=_prov(),
        instance_id="enc",
        arm=Arm.SYNTHETIC,
        decision_type=DecisionType.ENCODING,
        feature="g",
        dataset_id="disc",
    )
    return ds, inst


_SMALL = OracleConfig(downstream=DownstreamConfig(n_seeds=2, n_folds=3))


def test_record_is_well_formed_and_correctness_consistent() -> None:
    ds, inst = _discoverable()
    rec = ScoringOracle(_SMALL).score_instance(inst, ds, provenance=_prov())
    assert rec.record_type == "oracle"
    labels = [c.label for c in rec.candidates]
    assert rec.a_star in labels
    assert rec.a_star in rec.acceptable_set
    assert set(rec.acceptable_set) <= set(labels)
    # correctness flag matches membership in the acceptable set.
    for label, flag in rec.correctness:
        assert flag == (1 if label in rec.acceptable_set else 0)
    # The degenerate decision is discovered to be incorrect.
    assert dict(rec.correctness)["leave_as_numeric"] == 0
    assert rec.determinate is True


def test_record_json_round_trip() -> None:
    ds, inst = _discoverable()
    rec = ScoringOracle(_SMALL).score_instance(inst, ds, provenance=_prov())
    assert OracleRecord.model_validate_json(rec.model_dump_json()) == rec


def test_scoring_is_deterministic() -> None:
    ds, inst = _discoverable()
    a = ScoringOracle(_SMALL).score_instance(inst, ds, provenance=_prov())
    b = ScoringOracle(_SMALL).score_instance(inst, ds, provenance=_prov())
    assert a.a_star == b.a_star
    assert a.acceptable_set == b.acceptable_set
    assert a.correctness == b.correctness


def test_cache_hit_avoids_recompute() -> None:
    ds, inst = _discoverable()
    cache = OracleCache()
    oracle = ScoringOracle(_SMALL, cache=cache)
    oracle.score_instance(inst, ds, provenance=_prov())
    assert (cache.hits, cache.misses) == (0, 1)
    oracle.score_instance(inst, ds, provenance=_prov())
    assert cache.hits == 1  # second identical call is served from cache
    assert len(cache) == 1


def test_cache_is_content_addressed_by_config() -> None:
    ds, inst = _discoverable()
    cache = OracleCache()
    ScoringOracle(_SMALL, cache=cache).score_instance(inst, ds, provenance=_prov())
    other = OracleConfig(downstream=DownstreamConfig(n_seeds=3, n_folds=3))
    ScoringOracle(other, cache=cache).score_instance(inst, ds, provenance=_prov())
    assert len(cache) == 2  # different config → different key → new entry


def test_non_comparative_instance_records_insufficient_at() -> None:
    # transform on a categorical feature → no applicable candidates → non-comparative.
    meta = DatasetMetadata(
        dataset_id="nc",
        name="nc",
        arm=Arm.SYNTHETIC,
        n_rows=6,
        target="y",
        columns=(
            ColumnSpec(name="g", dtype="str", logical_type="categorical"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )
    ds = Dataset(
        meta, InMemorySource({"g": ("A", "B", "A", "B", "A", "B"), "y": (0, 1, 0, 1, 0, 1)})
    )
    inst = InstanceRecord(
        provenance=_prov(),
        instance_id="nc",
        arm=Arm.SYNTHETIC,
        decision_type=DecisionType.TRANSFORM,
        feature="g",
        dataset_id="nc",
    )
    rec = ScoringOracle(_SMALL).score_instance(inst, ds, provenance=_prov())
    assert rec.candidates == ()
    assert rec.indeterminacy_reason is IndeterminacyReason.INSUFFICIENT_A_T
    assert rec.determinate is False


def test_base_oracle_still_refuses_to_score() -> None:
    # The frozen Phase 4A skeleton is unchanged: its score_instance refuses.
    ds, inst = _discoverable()
    import pytest

    with pytest.raises(NotImplementedError):
        Oracle().score_instance(inst, ds, provenance=_prov())
