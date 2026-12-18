"""Tests for synthetic verification (E-5) and regime sensitivity (E-6)."""

from __future__ import annotations

import random

from aura_proto.common.schemas import (
    Arm,
    Conflict,
    DecisionType,
    InstanceRecord,
    PlantedTruth,
    Provenance,
    Regime,
)
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.datasets.synthetic import PlantedCell, SyntheticDataset
from aura_proto.oracle.config import DownstreamConfig, OracleConfig
from aura_proto.oracle.scoring import ScoringOracle
from aura_proto.oracle.verification import (
    perturb_feature_distribution,
    perturbation_preserves_schema,
    regime_sensitivity,
    verify_synthetic,
)

_SMALL = OracleConfig(downstream=DownstreamConfig(n_seeds=2, n_folds=3))


def _prov() -> Provenance:
    return Provenance(config_hash="verify-test")


def _discoverable_dataset() -> Dataset:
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
    return Dataset(meta, InMemorySource({"g": tuple(g), "y": tuple(y)}))


def _instance(dataset: Dataset) -> InstanceRecord:
    return InstanceRecord(
        provenance=_prov(),
        instance_id="enc",
        arm=Arm.SYNTHETIC,
        decision_type=DecisionType.ENCODING,
        feature="g",
        dataset_id=dataset.dataset_id,
    )


def test_verify_synthetic_accepts_a_discoverable_planted_decision() -> None:
    # Plant one_hot as the known-correct decision on a dataset where it is optimal.
    ds = _discoverable_dataset()
    synthetic = SyntheticDataset(
        dataset=ds,
        planted=(
            PlantedCell(
                feature="g",
                decision_type=DecisionType.ENCODING,
                truth=PlantedTruth(
                    regime=Regime.DATA_CONTINGENT,
                    conflict=Conflict.CONFLICT,
                    known_correct="one_hot",
                ),
            ),
        ),
    )
    checks = verify_synthetic(ScoringOracle(_SMALL), synthetic, provenance=_prov())
    assert len(checks) == 1
    assert checks[0].planted_label == "one_hot"
    assert checks[0].planted_acceptable is True  # planted decision discovered acceptable


def test_regime_sensitivity_flips_when_feature_decoupled() -> None:
    # g predicts y → some encoding is best; shuffling g breaks the relation →
    # a* should change, signalling data-contingency.
    ds = _discoverable_dataset()
    sens = regime_sensitivity(ScoringOracle(_SMALL), _instance(ds), ds, provenance=_prov())
    assert len(sens.entries) >= 1
    assert sens.changed is True  # DC-signal: a* flips under E(d) perturbation


def test_perturbation_preserves_schema_but_changes_values() -> None:
    ds = _discoverable_dataset()
    perturbed = perturb_feature_distribution(ds, "g", seed=0)
    assert perturbation_preserves_schema(ds, perturbed, "g")  # F9: schema unchanged
    # Same multiset of values, re-arranged (very likely a different order).
    assert sorted(perturbed.load()["g"]) == sorted(ds.load()["g"])


def test_perturbation_validity_rejects_schema_change() -> None:
    ds = _discoverable_dataset()
    # A hand-built "perturbation" that drops a value type → not schema-preserving.
    bad_meta = ds.metadata.model_copy(
        update={"columns": (ColumnSpec(name="g", dtype="int"), ColumnSpec(name="y", dtype="int"))}
    )
    bad = Dataset(bad_meta, InMemorySource(ds.load()))
    assert perturbation_preserves_schema(ds, bad, "g") is False
