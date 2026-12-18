"""Tests for content-addressed run hashing."""

from __future__ import annotations

import pytest

from aura_proto.common.config import RunConfig
from aura_proto.common.hashing import content_hash, run_id, short_hash


def test_hash_is_stable() -> None:
    obj = {"a": 1, "b": [1, 2, 3]}
    assert content_hash(obj) == content_hash(obj)


def test_hash_is_key_order_invariant() -> None:
    assert content_hash({"a": 1, "b": 2}) == content_hash({"b": 2, "a": 1})


def test_different_content_different_hash() -> None:
    assert content_hash({"a": 1}) != content_hash({"a": 2})


def test_short_hash_length() -> None:
    h = short_hash({"a": 1}, length=10)
    assert len(h) == 10
    assert content_hash({"a": 1}).startswith(h)


def test_short_hash_rejects_nonpositive_length() -> None:
    with pytest.raises(ValueError, match="positive"):
        short_hash({"a": 1}, length=0)


def test_run_id_from_pydantic_config_is_stable() -> None:
    cfg1 = RunConfig(name="x", experiment="E1")
    cfg2 = RunConfig(name="x", experiment="E1")
    assert run_id(cfg1) == run_id(cfg2)


def test_run_id_changes_with_config() -> None:
    cfg1 = RunConfig(name="x", experiment="E1")
    cfg2 = RunConfig(name="x", experiment="E3")
    assert run_id(cfg1) != run_id(cfg2)
