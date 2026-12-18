"""Tests for the synthetic generator framework (B3): typed params + reproducibility."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from aura_proto.common.seeds import SeedRegistry
from aura_proto.datasets.synthetic import (
    ColumnKind,
    ColumnPlan,
    GeneratorSpec,
    SyntheticGenerator,
)


def _spec() -> GeneratorSpec:
    return GeneratorSpec(
        name="toy",
        n_rows=50,
        target="t",
        columns=(
            ColumnPlan(name="g", kind=ColumnKind.NORMAL, mean=0.0, std=1.0),
            ColumnPlan(name="p", kind=ColumnKind.LOGNORMAL, mean=0.0, std=0.5),
            ColumnPlan(name="cat", kind=ColumnKind.CATEGORICAL, categories=("a", "b", "c")),
            ColumnPlan(name="code", kind=ColumnKind.ENCODED_CATEGORICAL, n_levels=4),
            ColumnPlan(name="t", kind=ColumnKind.UNIFORM_INT, low=0, high=1),
        ),
    )


def test_generation_is_reproducible_by_seed() -> None:
    spec = _spec()
    a = SyntheticGenerator(spec).generate(base_seed=7)
    b = SyntheticGenerator(spec).generate(base_seed=7)
    assert a.content_hash == b.content_hash
    assert a.load() == b.load()


def test_different_seed_changes_content() -> None:
    spec = _spec()
    a = SyntheticGenerator(spec).generate(base_seed=1)
    b = SyntheticGenerator(spec).generate(base_seed=2)
    assert a.content_hash != b.content_hash


def test_seed_registry_and_base_seed_agree() -> None:
    spec = _spec()
    from_registry = SyntheticGenerator(spec).generate(SeedRegistry(base=3))
    from_base = SyntheticGenerator(spec).generate(base_seed=3)
    assert from_registry.content_hash == from_base.content_hash


def test_generated_metadata_matches_spec() -> None:
    ds = SyntheticGenerator(_spec()).generate(base_seed=0)
    ds.validate()  # generated data must satisfy its own metadata
    assert ds.metadata.n_rows == 50
    assert ds.metadata.target == "t"
    assert ds.metadata.column("code").dtype == "int"
    assert ds.metadata.column("code").logical_type == "categorical"
    assert ds.metadata.column("g").logical_type is None


def test_lognormal_is_positive() -> None:
    ds = SyntheticGenerator(_spec()).generate(base_seed=0)
    assert all(v > 0 for v in ds.load()["p"])


def test_missingness_is_applied_and_reproducible() -> None:
    spec = GeneratorSpec(
        name="m",
        n_rows=200,
        columns=(ColumnPlan(name="x", kind=ColumnKind.NORMAL, missing_rate=0.3),),
    )
    a = SyntheticGenerator(spec).generate(base_seed=0)
    b = SyntheticGenerator(spec).generate(base_seed=0)
    missing = a.missing_counts()["x"]
    assert 0 < missing < 200  # some but not all missing
    assert a.load() == b.load()  # reproducible missingness


def test_param_validation() -> None:
    with pytest.raises(ValidationError):
        ColumnPlan(name="c", kind=ColumnKind.CATEGORICAL)  # missing categories
    with pytest.raises(ValidationError):
        ColumnPlan(name="c", kind=ColumnKind.ENCODED_CATEGORICAL, n_levels=1)  # need >= 2
    with pytest.raises(ValidationError):
        ColumnPlan(name="x", kind=ColumnKind.NORMAL, missing_rate=1.5)
    with pytest.raises(ValidationError):
        ColumnPlan(name="x", kind=ColumnKind.UNIFORM_INT, low=5, high=5)


def test_spec_validation() -> None:
    with pytest.raises(ValidationError):
        GeneratorSpec(name="z", n_rows=0, columns=(ColumnPlan(name="x", kind=ColumnKind.NORMAL),))
    with pytest.raises(ValidationError):
        GeneratorSpec(
            name="z",
            n_rows=5,
            columns=(
                ColumnPlan(name="x", kind=ColumnKind.NORMAL),
                ColumnPlan(name="x", kind=ColumnKind.NORMAL),  # duplicate
            ),
        )
    with pytest.raises(ValidationError):
        GeneratorSpec(
            name="z",
            n_rows=5,
            target="nope",
            columns=(ColumnPlan(name="x", kind=ColumnKind.NORMAL),),
        )


def test_spec_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ColumnPlan(name="x", kind=ColumnKind.NORMAL, surprise=1)  # type: ignore[call-arg]
