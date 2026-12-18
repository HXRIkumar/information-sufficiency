"""Tests for synthetic cell generation (B4): three cells, identities, manifest."""

from __future__ import annotations

from aura_proto.common.schemas import Conflict, DecisionType, Regime
from aura_proto.datasets.synthetic import generate_cell_suite


def test_suite_is_reproducible() -> None:
    a = generate_cell_suite(base_seed=0)
    b = generate_cell_suite(base_seed=0)
    assert a.dataset.content_hash == b.dataset.content_hash
    assert a.planted == b.planted


def test_suite_data_is_valid() -> None:
    suite = generate_cell_suite(base_seed=0, n_rows=120)
    suite.dataset.validate()
    assert suite.dataset.metadata.n_rows == 120


def test_three_cells_present() -> None:
    suite = generate_cell_suite(base_seed=0)
    cells = {(c.truth.regime, c.truth.conflict) for c in suite.planted}
    assert cells == {
        (Regime.PRIOR_DECIDABLE, Conflict.AGREE),  # PD-agree
        (Regime.DATA_CONTINGENT, Conflict.AGREE),  # DC-agree
        (Regime.DATA_CONTINGENT, Conflict.CONFLICT),  # DC-conflict
    }


def test_planted_identities_hold() -> None:
    # The schema enforces them, but assert the suite never plants an illegal cell.
    for cell in generate_cell_suite(base_seed=0).planted:
        if cell.truth.conflict is Conflict.CONFLICT:
            assert cell.truth.regime is Regime.DATA_CONTINGENT
        if cell.truth.regime is Regime.PRIOR_DECIDABLE:
            assert cell.truth.conflict is Conflict.AGREE


def test_planted_features_exist_with_expected_shape() -> None:
    suite = generate_cell_suite(base_seed=0)
    columns = {c.name: c for c in suite.dataset.metadata.columns}
    for cell in suite.planted:
        assert cell.feature in columns, "planted feature must be a real column"
    # The DC-conflict encoding cell is a numerically-encoded categorical (misleading name).
    conflict_cell = next(c for c in suite.planted if c.truth.conflict is Conflict.CONFLICT)
    assert conflict_cell.decision_type is DecisionType.ENCODING
    spec = columns[conflict_cell.feature]
    assert spec.dtype == "int" and spec.logical_type == "categorical"


def test_planted_for_lookup() -> None:
    suite = generate_cell_suite(base_seed=0)
    cell = suite.planted[0]
    assert suite.planted_for(cell.feature, cell.decision_type) is cell
    assert suite.planted_for("does_not_exist", DecisionType.IMPUTATION) is None


def test_known_correct_labels_are_admissible() -> None:
    from aura_proto.instances.decisions import admissible_set

    for cell in generate_cell_suite(base_seed=0).planted:
        assert cell.truth.known_correct in admissible_set(cell.decision_type)


def test_a_prior_is_planted_per_cell() -> None:
    from aura_proto.instances.decisions import admissible_set

    for cell in generate_cell_suite(base_seed=0).planted:
        truth = cell.truth
        assert truth.a_prior is not None  # a_prior planted for every synthetic cell
        assert truth.a_prior in admissible_set(cell.decision_type)
        if cell.truth.conflict is Conflict.AGREE:
            assert truth.a_prior == truth.known_correct
        else:  # conflict: schema-prior is the (wrong) different decision
            assert truth.a_prior != truth.known_correct


def test_conflict_cell_prior_is_the_numeric_leaning_decision() -> None:
    suite = generate_cell_suite(base_seed=0)
    conflict_cell = next(c for c in suite.planted if c.truth.conflict is Conflict.CONFLICT)
    assert conflict_cell.truth.known_correct == "one_hot"
    assert conflict_cell.truth.a_prior == "leave_as_numeric"


def test_target_is_computed_not_random() -> None:
    # The target now carries signal: it is not constant and not all-distinct noise.
    suite = generate_cell_suite(base_seed=0, n_rows=200)
    labels = suite.dataset.load()["label"]
    assert set(labels) == {0, 1}  # both classes present
    assert 0 < sum(labels) < len(labels)


def test_conflict_strength_is_tunable() -> None:
    # Different conflict strengths produce different datasets (the knob has effect).
    weak = generate_cell_suite(base_seed=0, conflict_strength=0.5)
    strong = generate_cell_suite(base_seed=0, conflict_strength=5.0)
    assert weak.dataset.content_hash != strong.dataset.content_hash
