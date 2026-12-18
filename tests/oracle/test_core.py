"""Tests for the oracle skeleton (Phase 4A — pre-scoring records, scoring refused)."""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import Arm, DecisionType, IndeterminacyReason, Provenance
from aura_proto.datasets import generate_cell_suite
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.instances import enumerate_instances
from aura_proto.oracle.config import OracleConfig
from aura_proto.oracle.core import Oracle, is_non_comparative


def _prov() -> Provenance:
    return Provenance(config_hash="core-test")


def test_skeleton_record_lists_candidates_without_scoring() -> None:
    suite = generate_cell_suite(base_seed=0)
    instances = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    oracle = Oracle()
    for gi in instances:
        rec = oracle.skeleton_record(gi.instance, suite.dataset, provenance=_prov())
        assert rec.record_type == "oracle"
        assert rec.instance_id == gi.instance.instance_id
        assert rec.dataset_hash == suite.dataset.content_hash
        assert [c.label for c in rec.candidates] == list(gi.admissible)
        # No scoring has happened.
        assert rec.a_star is None
        assert rec.acceptable_set == ()
        assert rec.correctness == ()
        assert rec.determinate is None
        # All candidate scores are empty placeholders.
        assert all(c.q_hat is None for c in rec.candidates)


def test_skeleton_marks_non_comparative() -> None:
    # A categorical column with no missingness: transform doesn't apply, encoding
    # has < 2 admissible once target absent? encoding keeps >= 2, so use transform
    # on a categorical via an explicit instance to force non-comparative.
    meta = DatasetMetadata(
        dataset_id="d",
        name="d",
        arm=Arm.SYNTHETIC,
        n_rows=4,
        columns=(ColumnSpec(name="c", dtype="str", logical_type="categorical"),),
    )
    ds = Dataset(meta, InMemorySource({"c": ("a", "b", "a", "c")}))
    instances = enumerate_instances(
        ds, provenance=_prov(), extra_candidates=[(DecisionType.TRANSFORM, "c")]
    )
    rec = Oracle().skeleton_record(instances[0].instance, ds, provenance=_prov())
    assert rec.indeterminacy_reason is IndeterminacyReason.INSUFFICIENT_A_T
    assert is_non_comparative(rec)
    assert rec.candidates == ()


def test_score_instance_refuses_in_phase_4a() -> None:
    suite = generate_cell_suite(base_seed=0)
    instances = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    oracle = Oracle()
    with pytest.raises(NotImplementedError, match="Phase 4B"):
        oracle.score_instance(instances[0].instance, suite.dataset, provenance=_prov())


def test_score_instance_refuses_even_if_scoring_flag_flipped() -> None:
    # Flipping the flag must not conjure a scoring implementation in 4A.
    suite = generate_cell_suite(base_seed=0)
    instances = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    oracle = Oracle(OracleConfig(scoring_enabled=True))
    with pytest.raises(NotImplementedError):
        oracle.score_instance(instances[0].instance, suite.dataset, provenance=_prov())


def test_candidates_for_matches_enumerator() -> None:
    suite = generate_cell_suite(base_seed=0)
    instances = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    oracle = Oracle()
    gi = next(g for g in instances if g.instance.feature == "income_usd")
    cset = oracle.candidates_for(gi.instance, suite.dataset)
    assert cset.comparative is True
    assert "log" in cset.admissible  # income is lognormal -> strictly positive
