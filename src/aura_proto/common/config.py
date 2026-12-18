"""Configuration loading.

A run is defined entirely by a config (Prototype Design v1 sec.10/sec.12):
selecting an experiment is a config change, not new code. Sprint 0 provides a
typed, validated loader with a small frozen core and ``extra="allow"`` so later
sprints can add their own sections without touching this module.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


class SeedConfig(BaseModel):
    """Base seed from which all per-stream seeds are derived (see ``seeds``)."""

    model_config = ConfigDict(extra="forbid")

    base: int = 0


class RunConfig(BaseModel):
    """Top-level run configuration.

    The core fields are validated strictly; unknown sections are permitted
    (``extra="allow"``) so future sprints (oracle, models, datasets, stats) can
    extend the config without modifying this loader.
    """

    model_config = ConfigDict(extra="allow")

    name: str
    experiment: str = "none"
    seeds: SeedConfig = Field(default_factory=SeedConfig)
    levels: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Canonical, JSON-serializable view (used for hashing/provenance)."""
        return self.model_dump(mode="json")


def load_config(path: str | Path) -> RunConfig:
    """Load and validate a YAML run config.

    Raises:
        FileNotFoundError: if the path does not exist.
        ValueError: if the file is not a YAML mapping or fails validation.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"config not found: {p}")
    with p.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError(f"config root must be a mapping, got {type(raw).__name__}: {p}")
    return RunConfig.model_validate(raw)


__all__ = ["RunConfig", "SeedConfig", "load_config"]
