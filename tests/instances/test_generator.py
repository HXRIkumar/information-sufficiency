"""Tests for the decision-instance generator (C2): determinism + integration."""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import Arm, DecisionType, InstanceRecord, Provenance
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.datasets.synthetic import generate_cell_suite
from aura_proto.instances.generator import (
    enumerate_instances,
    feature_context,
    instance_id,
)


def _prov() -> Provenance:
    return Provenance(config_hash="test")


def test_feature_context_from_dataset() -> None:
    suite = generate_cell_suite(base_seed=0)
    ds = suite.dataset
    num = feature_context(ds, "temperature_c")
    assert num.is_numeric and not num.is_categorical
    pos = feature_context(ds, "income_usd")
    assert pos.is_numeric and pos.all_positive is True  # lognormal -> strictly positive
    code = feature_context(ds, "region_code")  # numerically-encoded categorical
    assert code.is_categorical and not code.is_numeric
    assert num.has_target  # a target column exists and differs from the feature


def test_enumerate_with_planted_carries_truth() -> None:
    suite = generate_cell_suite(base_seed=0)
    generated = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    assert len(generated) == len(suite.planted)
    by_feature = {g.instance.feature: g for g in generated}
    for cell in suite.planted:
        g = by_feature[cell.feature]
        assert g.planted is not None
        assert g.planted.instance_id == g.instance.instance_id
        assert g.planted.planted == cell.truth
        assert isinstance(g.instance, InstanceRecord)
        assert g.instance.arm is Arm.SYNTHETIC
        assert g.instance.decision_type is cell.decision_type
        assert g.comparative  # all three planted cells keep >= 2 admissible labels


def test_instance_ids_are_stable_across_regeneration() -> None:
    a = generate_cell_suite(base_seed=0)
    b = generate_cell_suite(base_seed=0)
    ids_a = [
        g.instance.instance_id
        for g in enumerate_instances(a.dataset, provenance=_prov(), planted=a.planted)
    ]
    ids_b = [
        g.instance.instance_id
        for g in enumerate_instances(b.dataset, provenance=_prov(), planted=b.planted)
    ]
    assert ids_a == ids_b


def test_instance_id_tracks_dataset_version() -> None:
    a = generate_cell_suite(base_seed=0).dataset
    b = generate_cell_suite(base_seed=1).dataset  # different content -> different version
    assert instance_id(DecisionType.TYPE_INFERENCE, "temperature_c", a) != instance_id(
        DecisionType.TYPE_INFERENCE, "temperature_c", b
    )


def test_enumeration_order_is_deterministic() -> None:
    suite = generate_cell_suite(base_seed=0)
    generated = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    keys = [(g.instance.decision_type.value, g.instance.feature) for g in generated]
    assert keys == sorted(keys)


def test_non_comparative_marking_via_extra_candidate() -> None:
    suite = generate_cell_suite(base_seed=0)
    # transform on a logical-categorical feature does not apply -> non-comparative.
    generated = enumerate_instances(
        suite.dataset,
        provenance=_prov(),
        extra_candidates=[(DecisionType.TRANSFORM, "region_code")],
    )
    assert len(generated) == 1
    assert generated[0].admissible == ()
    assert generated[0].comparative is False
    assert generated[0].planted is None  # no planted cell for this pair


def test_default_enumeration_covers_applicable_pairs_only() -> None:
    suite = generate_cell_suite(base_seed=0)
    generated = enumerate_instances(suite.dataset, provenance=_prov())
    # No imputation instances: the suite has no missingness.
    assert not any(g.instance.decision_type is DecisionType.IMPUTATION for g in generated)
    # Every emitted pair genuinely applies (so each has a non-empty A_t).
    assert all(g.admissible for g in generated)
    # type inference is emitted for every column.
    type_inf_features = {
        g.instance.feature
        for g in generated
        if g.instance.decision_type is DecisionType.TYPE_INFERENCE
    }
    assert type_inf_features == set(suite.dataset.metadata.column_names)


def test_unknown_feature_raises() -> None:
    suite = generate_cell_suite(base_seed=0)
    with pytest.raises(KeyError, match="unknown feature"):
        enumerate_instances(
            suite.dataset,
            provenance=_prov(),
            extra_candidates=[(DecisionType.TRANSFORM, "no_such_column")],
        )


def test_imputation_enumerated_when_missingness_present() -> None:
    meta = DatasetMetadata(
        dataset_id="d",
        name="d",
        arm=Arm.SYNTHETIC,
        n_rows=3,
        columns=(ColumnSpec(name="x", dtype="float"),),
    )
    ds = Dataset(meta, InMemorySource({"x": (1.0, None, 3.0)}))
    generated = enumerate_instances(ds, provenance=_prov())
    assert any(g.instance.decision_type is DecisionType.IMPUTATION for g in generated)
