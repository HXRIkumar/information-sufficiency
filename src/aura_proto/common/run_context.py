"""Run context.

Ties together the Sprint 0 foundation: a config yields a content-addressed run
id (a directory under ``runs/``), a deterministic seed registry, named
append-only record stores, and a written provenance snapshot. This is the
integration seam later sprints build on; it contains no research logic.
"""

from __future__ import annotations

import json
from pathlib import Path

from .config import RunConfig
from .hashing import run_id
from .logging_store import RecordStore
from .provenance import capture_environment, code_version
from .schemas import Provenance
from .seeds import SeedRegistry


class RunContext:
    """A single reproducible run rooted at ``runs/<run_id>``."""

    def __init__(self, config: RunConfig, runs_root: str | Path = "runs") -> None:
        self.config = config
        self.run_id = run_id(config)
        self.dir = Path(runs_root) / self.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.seeds = SeedRegistry(base=config.seeds.base)

    def store(self, name: str) -> RecordStore:
        """An append-only record store named ``<name>.jsonl`` in this run dir."""
        return RecordStore(self.dir / f"{name}.jsonl")

    def provenance(self) -> Provenance:
        """A provenance stamp for records produced in this run."""
        return Provenance(config_hash=self.run_id, code_version=code_version())

    def write_provenance(self) -> Path:
        """Write a ``provenance.json`` snapshot and return its path."""
        snapshot = {
            "run_id": self.run_id,
            "config": self.config.to_dict(),
            "seeds_base": self.config.seeds.base,
            "environment": capture_environment(),
        }
        out = self.dir / "provenance.json"
        out.write_text(json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8")
        return out


__all__ = ["RunContext"]
