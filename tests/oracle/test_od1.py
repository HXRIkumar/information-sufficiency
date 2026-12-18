"""Tests for OD-1: harness contamination-avoidance, per-family a*, three-way
determinacy classifier, two separate views, RandomForest excluded from a*."""

from __future__ import annotations

from aura_proto.common.schemas import (
    Arm,
    DecisionType,
    FamilyResult,
    IndeterminacyReason,
    InstanceRecord,
    Provenance,
    SecondaryDeterminacy,
)
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.oracle.config import DownstreamConfig, OracleConfig
from aura_proto.oracle.downstream import score_candidates
from aura_proto.oracle.leakage import Fold
from aura_proto.oracle.pipeline import assemble_fold
from aura_proto.oracle.scoring import ScoringOracle, classify_secondary


def _prov() -> Provenance:
    return Provenance(config_hash="od1-test")


def _fr(family: str, determinate: bool, acceptable: tuple[str, ...]) -> FamilyResult:
    return FamilyResult(
        family=family,
        a_star=acceptable[0] if acceptable else None,
        acceptable_set=acceptable,
        determinate=determinate,
        indeterminacy_reason=(
            IndeterminacyReason.NONE if determinate else IndeterminacyReason.ALL_ACCEPTABLE
        ),
    )


# --- D3: three-way determinacy classifier (all branches) ----------------------


def test_classify_globally_determinate() -> None:
    p = _fr("hist_gradient_boosting", True, ("a",))
    s = _fr("logistic_regression", True, ("a",))
    assert classify_secondary(p, s) is SecondaryDeterminacy.GLOBALLY_DETERMINATE


def test_classify_model_dependent_when_sets_differ() -> None:
    p = _fr("hist_gradient_boosting", True, ("a", "b"))
    s = _fr("logistic_regression", True, ("a",))
    assert classify_secondary(p, s) is SecondaryDeterminacy.MODEL_DEPENDENT


def test_classify_model_dependent_when_exactly_one_determinate() -> None:
    # The transform-cell case: indeterminate under trees, determinate under LR.
    p = _fr("hist_gradient_boosting", False, ("a", "b", "c"))
    s = _fr("logistic_regression", True, ("a",))
    assert classify_secondary(p, s) is SecondaryDeterminacy.MODEL_DEPENDENT


def test_classify_indeterminate_when_neither_discriminates() -> None:
    p = _fr("hist_gradient_boosting", False, ("a", "b"))
    s = _fr("logistic_regression", False, ("a", "b"))
    assert classify_secondary(p, s) is SecondaryDeterminacy.INDETERMINATE


# --- D1 harness: contamination-avoidance (studied feature untouched by harness) ----


def _numeric_dataset() -> Dataset:
    # studied feature x has a large mean; h is a reference numeric column.
    meta = DatasetMetadata(
        dataset_id="h",
        name="h",
        arm=Arm.SYNTHETIC,
        n_rows=8,
        target="y",
        columns=(
            ColumnSpec(name="x", dtype="float"),
            ColumnSpec(name="h", dtype="float"),
            ColumnSpec(name="y", dtype="int"),
        ),
    )
    data = {
        "x": tuple(1000.0 + i for i in range(8)),
        "h": tuple(float(i) for i in range(8)),
        "y": (0, 1, 0, 1, 0, 1, 0, 1),
    }
    return Dataset(meta, InMemorySource(data))


_FOLD = Fold(index=0, train=(0, 1, 2, 3, 4, 5), test=(6, 7))


def test_harness_does_not_scale_studied_feature_for_transform() -> None:
    # transform/none: the studied feature must stay raw (harness must NOT standardize
    # it, or none ≈ standardize would pre-empt the decision under test).
    m = assemble_fold(
        _numeric_dataset(),
        _FOLD,
        decision_type=DecisionType.TRANSFORM,
        feature="x",
        candidate_label="none",
    )
    studied = m.x_train[:, 0]  # studied feature block is first
    reference = m.x_train[:, -1]  # the harness-encoded reference column h
    assert studied.mean() > 100  # raw ~1000s — NOT standardized by the harness
    assert abs(reference.mean()) < 1e-6  # harness DID standardize the other column


def test_candidate_not_harness_controls_studied_block_scaling() -> None:
    ds = _numeric_dataset()
    none_m = assemble_fold(
        ds, _FOLD, decision_type=DecisionType.TRANSFORM, feature="x", candidate_label="none"
    )
    std_m = assemble_fold(
        ds, _FOLD, decision_type=DecisionType.TRANSFORM, feature="x", candidate_label="standardize"
    )
    # The candidate (not the harness) determines the studied feature's representation:
    assert none_m.x_train[:, 0].mean() > 100  # none → raw
    assert abs(std_m.x_train[:, 0].mean()) < 1e-6  # standardize → standardized


# --- D2/D3: per-family a*, two separate views (scoring) -----------------------

# 5 seeds give the τ test power; the cell suite's DC-conflict cell is the validated
# case where the families genuinely diverge (integer-coded categorical).
_SMALL = OracleConfig(downstream=DownstreamConfig(n_seeds=5, n_folds=3))


def _encoding_instance() -> tuple[Dataset, InstanceRecord]:
    """The cell suite's DC-conflict `region_code` encoding instance (the real H3 cell)."""
    from aura_proto.datasets.synthetic import generate_cell_suite
    from aura_proto.instances import enumerate_instances

    suite = generate_cell_suite(base_seed=0)
    generated = enumerate_instances(suite.dataset, provenance=_prov(), planted=suite.planted)
    inst = next(g.instance for g in generated if g.instance.decision_type is DecisionType.ENCODING)
    return suite.dataset, inst


def test_both_views_present_and_separate() -> None:
    ds, inst = _encoding_instance()
    rec = ScoringOracle(_SMALL).score_instance(inst, ds, provenance=_prov())
    assert rec.primary_view is not None and rec.secondary_view is not None
    # Primary view is HistGB alone (the headline); flat fields mirror it.
    assert rec.primary_view.family == "hist_gradient_boosting"
    assert rec.a_star == rec.primary_view.a_star
    assert rec.acceptable_set == rec.primary_view.acceptable_set
    assert rec.determinate == rec.primary_view.determinate
    # Secondary view carries both families, separately; HistGB result == primary view.
    fams = [f.family for f in rec.secondary_view.families]
    assert fams == ["hist_gradient_boosting", "logistic_regression"]
    hist = next(f for f in rec.secondary_view.families if f.family == "hist_gradient_boosting")
    assert hist.acceptable_set == rec.primary_view.acceptable_set


def test_per_family_a_star_diverges_and_classifies_model_dependent() -> None:
    ds, inst = _encoding_instance()
    rec = ScoringOracle(_SMALL).score_instance(inst, ds, provenance=_prov())
    hist = next(f for f in rec.secondary_view.families if f.family == "hist_gradient_boosting")
    lr = next(f for f in rec.secondary_view.families if f.family == "logistic_regression")
    # The integer-coded categorical is fine for trees but wrong-as-numeric for LR:
    assert "leave_as_numeric" in hist.acceptable_set
    assert "leave_as_numeric" not in lr.acceptable_set
    assert rec.secondary_view.determinacy is SecondaryDeterminacy.MODEL_DEPENDENT


# --- D1: RandomForest is only a probe, never feeds a* -------------------------


def test_random_forest_probe_is_reported_but_excluded_from_a_star() -> None:
    ds, inst = _encoding_instance()
    cfg = OracleConfig(
        downstream=DownstreamConfig(n_seeds=2, n_folds=2, robustness_probe_family="random_forest")
    )
    bundles = score_candidates(
        ds, inst.decision_type, inst.feature, ("one_hot", "leave_as_numeric"), config=cfg
    )
    agg_families = {fam for fam, _ in bundles["one_hot"].per_family_scores}
    seed_families = {fam for fam, _ in bundles["one_hot"].per_seed_by_family}
    assert "random_forest" in agg_families  # reported as a probe
    assert "random_forest" not in seed_families  # but never fed to the per-family τ / a*
    assert seed_families == {"hist_gradient_boosting", "logistic_regression"}
