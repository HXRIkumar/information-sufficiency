"""Tests for the representation builder (Phase 3, C3+C4)."""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import Arm, InfoLevel
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.datasets.synthetic import generate_cell_suite
from aura_proto.representation.builder import (
    CategoricalStats,
    NumericStats,
    Representation,
    RepresentationBuilder,
    build_representation,
)

_ALL_LEVELS = tuple(InfoLevel)


def _suite_builder() -> RepresentationBuilder:
    return RepresentationBuilder(generate_cell_suite(base_seed=0, n_rows=40).dataset, sample_size=5)


@pytest.mark.parametrize("level", _ALL_LEVELS)
def test_render_is_deterministic(level: InfoLevel) -> None:
    b = _suite_builder()
    a = b.build("region_code", level, render_seed=123)
    c = b.build("region_code", level, render_seed=123)
    assert a == c
    assert a.render_text() == c.render_text()


@pytest.mark.parametrize("level", _ALL_LEVELS)
def test_builder_is_pure_function(level: InfoLevel) -> None:
    # Two independent builders over the same (regenerated) dataset agree.
    a = build_representation(
        generate_cell_suite(base_seed=0, n_rows=40).dataset,
        "income_usd",
        level,
        render_seed=9,
        sample_size=5,
    )
    b = build_representation(
        generate_cell_suite(base_seed=0, n_rows=40).dataset,
        "income_usd",
        level,
        render_seed=9,
        sample_size=5,
    )
    assert a == b


def test_l0_shows_all_rows() -> None:
    rep = _suite_builder().build("region_code", InfoLevel.L0, render_seed=0)
    assert rep.rows is not None
    assert rep.n_rows_shown == rep.n_rows_total == 40
    assert len(rep.rows) == 40
    assert rep.statistics is None and rep.relations is None


def test_l1_sample_is_bounded_and_reproducible() -> None:
    b = _suite_builder()
    rep = b.build("region_code", InfoLevel.L1, render_seed=42)
    assert rep.rows is not None
    assert rep.n_rows_shown == 5  # min(sample_size, n_rows)
    # Reproducible across builder instances with the same seed.
    again = _suite_builder().build("region_code", InfoLevel.L1, render_seed=42)
    assert rep.rows == again.rows
    # A different seed (very likely) yields a different sample.
    other = b.build("region_code", InfoLevel.L1, render_seed=43)
    assert other.rows != rep.rows


def test_l1_sample_size_capped_at_n_rows() -> None:
    b = RepresentationBuilder(generate_cell_suite(base_seed=0, n_rows=3).dataset, sample_size=100)
    rep = b.build("region_code", InfoLevel.L1, render_seed=1)
    assert rep.n_rows_shown == 3
    assert rep.rows is not None and len(rep.rows) == 3


def test_l2_has_no_records_but_has_stats_and_relations() -> None:
    rep = _suite_builder().build("region_code", InfoLevel.L2, render_seed=0)
    assert rep.rows is None  # L2 exposes NO individual records
    assert rep.statistics is not None and len(rep.statistics) == 4
    assert rep.relations is not None  # pairwise numeric relations present


def test_l2_encoded_categorical_uses_numeric_stats_not_truth_label() -> None:
    # region_code has storage dtype int + logical_type "categorical" (truth-side).
    # The renderer must use storage dtype only -> NumericStats, never leaking the label.
    rep = _suite_builder().build("region_code", InfoLevel.L2, render_seed=0)
    by_name = {cs.name: cs.stats for cs in rep.statistics or ()}
    assert isinstance(by_name["region_code"], NumericStats)
    # n_unique exposes the distributional signal (few distinct integers) without the
    # label; the cell suite's region cardinality (DEFAULT_N_CATEGORIES) bounds it.
    from aura_proto.datasets.synthetic import DEFAULT_N_CATEGORIES

    assert by_name["region_code"].n_unique <= DEFAULT_N_CATEGORIES


def test_l2_categorical_storage_uses_categorical_stats() -> None:
    meta = DatasetMetadata(
        dataset_id="c",
        name="c",
        arm=Arm.SYNTHETIC,
        n_rows=5,
        columns=(ColumnSpec(name="g", dtype="str", logical_type="categorical"),),
    )
    ds = Dataset(meta, InMemorySource({"g": ("a", "b", "a", "a", "b")}))
    rep = RepresentationBuilder(ds).build("g", InfoLevel.L2, render_seed=0)
    stats = (rep.statistics or ())[0].stats
    assert isinstance(stats, CategoricalStats)
    assert stats.n_unique == 2
    assert stats.top[0] == ("a", 3)  # most frequent first


def test_l3_carries_schema_and_semantics_but_no_data() -> None:
    rep = _suite_builder().build("region_code", InfoLevel.L3, render_seed=0)
    assert rep.rows is None and rep.statistics is None and rep.relations is None
    feature_view = next(c for c in rep.columns if c.is_feature)
    assert feature_view.name == "region_code"
    assert feature_view.semantic is not None  # documented semantics present at L3


def test_l4_strips_names_and_semantics_identifies_by_index() -> None:
    rep = _suite_builder().build("region_code", InfoLevel.L4, render_seed=0)
    assert all(c.name is None and c.semantic is None for c in rep.columns)
    assert all(c.dtype for c in rep.columns)  # dtypes retained
    feature_view = next(c for c in rep.columns if c.is_feature)
    assert feature_view.index == rep.feature_index
    text = rep.render_text()
    assert "region_code" not in text and "income_usd" not in text


def test_evidence_boundary_l0l2_present_l3_absent() -> None:
    b = _suite_builder()
    l0 = b.build("income_usd", InfoLevel.L0, render_seed=0)
    l2 = b.build("income_usd", InfoLevel.L2, render_seed=0)
    l3 = b.build("income_usd", InfoLevel.L3, render_seed=0)
    # Distributional evidence exists at L0 (rows) and L2 (stats) ...
    assert l0.rows is not None
    assert l2.statistics is not None
    # ... and is entirely withheld at L3.
    assert l3.rows is None and l3.statistics is None and l3.relations is None


@pytest.mark.parametrize("level", _ALL_LEVELS)
def test_serialization_round_trip(level: InfoLevel) -> None:
    rep = _suite_builder().build("income_usd", level, render_seed=5)
    assert Representation.model_validate_json(rep.model_dump_json()) == rep


def test_unknown_feature_raises() -> None:
    with pytest.raises(KeyError, match="unknown feature"):
        _suite_builder().build("nope", InfoLevel.L3, render_seed=0)


def test_builder_rejects_bad_config() -> None:
    ds = generate_cell_suite(base_seed=0).dataset
    with pytest.raises(ValueError, match="sample_size"):
        RepresentationBuilder(ds, sample_size=0)
    with pytest.raises(ValueError, match="top_k"):
        RepresentationBuilder(ds, top_k=0)


def test_numeric_stats_handle_all_missing_column() -> None:
    meta = DatasetMetadata(
        dataset_id="m",
        name="m",
        arm=Arm.SYNTHETIC,
        n_rows=3,
        columns=(ColumnSpec(name="x", dtype="float"),),
    )
    ds = Dataset(meta, InMemorySource({"x": (None, None, None)}))
    rep = RepresentationBuilder(ds).build("x", InfoLevel.L2, render_seed=0)
    stats = (rep.statistics or ())[0].stats
    assert isinstance(stats, NumericStats)
    assert stats.count == 0 and stats.n_missing == 3
    assert stats.mean is None and stats.stdev is None
