"""Tests for deterministic seed management."""

from __future__ import annotations

from aura_proto.common.seeds import SeedRegistry, derive_seed


def test_derive_seed_is_deterministic() -> None:
    assert derive_seed(0, "render") == derive_seed(0, "render")


def test_distinct_names_distinct_seeds() -> None:
    assert derive_seed(0, "render") != derive_seed(0, "downstream")


def test_distinct_base_distinct_seeds() -> None:
    assert derive_seed(0, "render") != derive_seed(1, "render")


def test_seeds_in_positive_range() -> None:
    seed = derive_seed(123, "anything")
    assert 0 <= seed < (1 << 63)


def test_registry_memoizes_and_reports() -> None:
    reg = SeedRegistry(base=42)
    s1 = reg.seed_for("a")
    s2 = reg.seed_for("a")
    assert s1 == s2
    reg.seed_for("b")
    assert set(reg.issued()) == {"a", "b"}


def test_python_rng_reproducible() -> None:
    reg1 = SeedRegistry(base=5)
    reg2 = SeedRegistry(base=5)
    seq1 = [reg1.python_rng("x").random() for _ in range(3)]
    seq2 = [reg2.python_rng("x").random() for _ in range(3)]
    assert seq1 == seq2


def test_registry_independent_of_base_when_different() -> None:
    reg_a = SeedRegistry(base=1)
    reg_b = SeedRegistry(base=2)
    assert reg_a.seed_for("stream") != reg_b.seed_for("stream")
