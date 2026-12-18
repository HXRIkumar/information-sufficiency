"""Tests for the downstream procedure 𝔇 (E-2): determinism + degenerate handling."""

from __future__ import annotations

import random

from aura_proto.common.schemas import Arm, DecisionType
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.oracle.config import DownstreamConfig, OracleConfig
from aura_proto.oracle.downstream import score_candidates


def _discoverable_dataset(n: int = 90) -> Dataset:
    # Target depends on category 'g'; 'leave_as_numeric' on a string cat is degenerate.
    rng = random.Random(0)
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


_SMALL = OracleConfig(downstream=DownstreamConfig(n_seeds=2, n_folds=3))


def test_score_candidates_is_deterministic() -> None:
    ds = _discoverable_dataset()
    labels = ("one_hot", "leave_as_numeric")
    a = score_candidates(ds, DecisionType.ENCODING, "g", labels, config=_SMALL)
    b = score_candidates(ds, DecisionType.ENCODING, "g", labels, config=_SMALL)
    for label in labels:
        assert a[label].per_seed_scores == b[label].per_seed_scores
        assert a[label].q_hat == b[label].q_hat


def test_per_seed_scores_have_expected_length() -> None:
    ds = _discoverable_dataset()
    bundles = score_candidates(ds, DecisionType.ENCODING, "g", ("one_hot",), config=_SMALL)
    assert len(bundles["one_hot"].per_seed_scores) == _SMALL.downstream.n_seeds


def test_proper_encoding_beats_degenerate() -> None:
    ds = _discoverable_dataset()
    bundles = score_candidates(
        ds, DecisionType.ENCODING, "g", ("one_hot", "leave_as_numeric"), config=_SMALL
    )
    assert bundles["one_hot"].q_hat > bundles["leave_as_numeric"].q_hat


def test_correctness_families_are_histgb_and_lr() -> None:
    # OD-1 D1: correctness-defining families are HistGB + L2-LR (RandomForest removed).
    ds = _discoverable_dataset()
    bundles = score_candidates(ds, DecisionType.ENCODING, "g", ("one_hot",), config=_SMALL)
    families = {fam for fam, _ in bundles["one_hot"].per_family_scores}
    assert families == {"hist_gradient_boosting", "logistic_regression"}
    # per-seed scores are retained per correctness family (fed to the per-family τ).
    per_seed_fams = {fam for fam, _ in bundles["one_hot"].per_seed_by_family}
    assert per_seed_fams == {"hist_gradient_boosting", "logistic_regression"}


def test_random_forest_excluded_from_correctness_set() -> None:
    # RandomForest must never be a correctness family (it does not feed a*).
    ds = _discoverable_dataset()
    bundles = score_candidates(ds, DecisionType.ENCODING, "g", ("one_hot",), config=_SMALL)
    per_seed_fams = {fam for fam, _ in bundles["one_hot"].per_seed_by_family}
    assert "random_forest" not in per_seed_fams


def test_degenerate_small_dataset_does_not_crash() -> None:
    # Tiny dataset / few rows per fold must not raise (U5 degenerate-fold robustness).
    meta = DatasetMetadata(
        dataset_id="tiny",
        name="tiny",
        arm=Arm.SYNTHETIC,
        n_rows=12,
        target="y",
        columns=(ColumnSpec(name="x", dtype="float"), ColumnSpec(name="y", dtype="int")),
    )
    rng = random.Random(1)
    ds = Dataset(
        meta,
        InMemorySource({"x": tuple(rng.gauss(0, 1) for _ in range(12)), "y": tuple([0, 1] * 6)}),
    )
    cfg = OracleConfig(downstream=DownstreamConfig(n_seeds=1, n_folds=2))
    bundles = score_candidates(ds, DecisionType.TRANSFORM, "x", ("none", "standardize"), config=cfg)
    assert set(bundles) == {"none", "standardize"}
    for b in bundles.values():
        assert len(b.per_seed_scores) == 1
