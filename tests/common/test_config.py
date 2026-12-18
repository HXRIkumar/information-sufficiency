"""Tests for config loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from aura_proto.common.config import RunConfig, load_config


def test_load_minimal_config(tmp_path: Path) -> None:
    cfg_path = tmp_path / "run.yaml"
    cfg_path.write_text("name: smoke\nexperiment: E1\nseeds:\n  base: 7\n", encoding="utf-8")
    cfg = load_config(cfg_path)
    assert isinstance(cfg, RunConfig)
    assert cfg.name == "smoke"
    assert cfg.experiment == "E1"
    assert cfg.seeds.base == 7
    assert cfg.levels == []


def test_defaults_applied(tmp_path: Path) -> None:
    cfg_path = tmp_path / "run.yaml"
    cfg_path.write_text("name: only-name\n", encoding="utf-8")
    cfg = load_config(cfg_path)
    assert cfg.experiment == "none"
    assert cfg.seeds.base == 0


def test_extra_sections_allowed(tmp_path: Path) -> None:
    cfg_path = tmp_path / "run.yaml"
    cfg_path.write_text("name: fwd\noracle:\n  tau_alpha: 0.05\n", encoding="utf-8")
    cfg = load_config(cfg_path)
    # Unknown sections are preserved for forward compatibility.
    assert cfg.to_dict()["oracle"] == {"tau_alpha": 0.05}


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nope.yaml")


def test_non_mapping_root_raises(tmp_path: Path) -> None:
    cfg_path = tmp_path / "bad.yaml"
    cfg_path.write_text("- just\n- a\n- list\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must be a mapping"):
        load_config(cfg_path)


def test_empty_file_raises_validation(tmp_path: Path) -> None:
    cfg_path = tmp_path / "empty.yaml"
    cfg_path.write_text("", encoding="utf-8")
    # Empty file -> {} -> missing required `name` -> validation error.
    with pytest.raises(Exception, match="name"):
        load_config(cfg_path)
