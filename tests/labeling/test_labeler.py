"""Tests for the regime/conflict/prior labeler (F1/F2)."""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import (
    Arm,
    Conflict,
    DecisionType,
    InstanceRecord,
    LabelSource,
    Provenance,
    Regime,
)
from aura_proto.datasets import generate_cell_suite
from aura_proto.instances import enumerate_instances
from aura_proto.labeling import (
    NotImplementedPriorEngine,
    ingest_expert_labels,
    label_real,
    label_synthetic_corpus,
)


def _prov() -> Provenance:
    return Provenance(config_hash="label-test")


def test_synthetic_labels_match_planted_truth() -> None:
    suite = generate_cell_suite(base_seed=0)
    generated = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    labels = label_synthetic_corpus(generated, provenance=_prov())
    assert len(labels) == len(suite.planted)
    by_id = {rec.instance_id: rec for rec in labels}
    for gi in generated:
        if gi.planted is None:
            continue
        rec = by_id[gi.instance.instance_id]
        assert rec.regime is gi.planted.planted.regime
        assert rec.conflict is gi.planted.planted.conflict
        assert rec.source is LabelSource.CONSTRUCTION
        # The synthetic labeler now emits the planted a_prior (Q-LABEL-1 resolved).
        assert rec.a_prior == gi.planted.planted.a_prior
        assert rec.a_prior is not None
        if rec.conflict is Conflict.AGREE:
            assert rec.a_prior == gi.planted.planted.known_correct
        else:
            assert rec.a_prior != gi.planted.planted.known_correct
        # Identity holds (it was enforced at planting time).
        if rec.conflict is Conflict.CONFLICT:
            assert rec.regime is Regime.DATA_CONTINGENT


def _instance() -> InstanceRecord:
    return InstanceRecord(
        provenance=_prov(),
        instance_id="i1",
        arm=Arm.SYNTHETIC,
        decision_type=DecisionType.ENCODING,
        feature="g",
        dataset_id="d",
    )


def test_label_real_conflict_implies_dc() -> None:
    # a_prior != a* → conflict → regime forced to DC even if dc_signal is False.
    rec = label_real(
        _instance(),
        a_prior="leave_as_numeric",
        a_star="one_hot",
        dc_signal=False,
        provenance=_prov(),
    )
    assert rec.conflict is Conflict.CONFLICT
    assert rec.regime is Regime.DATA_CONTINGENT
    assert rec.a_prior == "leave_as_numeric"
    assert rec.source is LabelSource.ORACLE


def test_label_real_agree_pd() -> None:
    rec = label_real(
        _instance(), a_prior="one_hot", a_star="one_hot", dc_signal=False, provenance=_prov()
    )
    assert rec.conflict is Conflict.AGREE
    assert rec.regime is Regime.PRIOR_DECIDABLE


def test_label_real_agree_but_dc_signal() -> None:
    # Prior agrees with a*, but the correct decision still needed evidence → DC-agree.
    rec = label_real(
        _instance(), a_prior="one_hot", a_star="one_hot", dc_signal=True, provenance=_prov()
    )
    assert rec.conflict is Conflict.AGREE
    assert rec.regime is Regime.DATA_CONTINGENT


def test_ingest_expert_labels() -> None:
    rows = [
        {
            "instance_id": "i1",
            "regime": "DC",
            "conflict": "conflict",
            "a_prior": "leave_as_numeric",
        },
        {"instance_id": "i2", "regime": "PD", "conflict": "agree"},
    ]
    recs = ingest_expert_labels(rows, provenance=_prov())
    assert [r.source for r in recs] == [LabelSource.EXPERT, LabelSource.EXPERT]
    assert recs[0].regime is Regime.DATA_CONTINGENT and recs[0].a_prior == "leave_as_numeric"
    assert recs[1].regime is Regime.PRIOR_DECIDABLE and recs[1].a_prior is None


def test_prior_engine_is_deferred() -> None:
    from aura_proto.instances.decisions import FeatureContext

    engine = NotImplementedPriorEngine()
    ctx = FeatureContext(feature="g", dtype="str", is_numeric=False, is_categorical=True)
    with pytest.raises(NotImplementedError, match="Q5"):
        engine.a_prior(ctx)
