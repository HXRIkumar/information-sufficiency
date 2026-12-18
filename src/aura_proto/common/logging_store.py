"""Logging / provenance framework.

An append-only JSONL record store (Prototype Design v1 sec.11). Records are
immutable: there is a write path and a read path, but deliberately no update or
delete API — a correction is a new record. Raw prompt/response fields are stored
verbatim on the records themselves (see ``schemas.ElicitationRecord``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Callable, Iterable, Iterator

    from .schemas import Record


class RecordStore:
    """Append-only JSONL store for provenanced records.

    The store is intentionally minimal and write-once-per-line: appends never
    rewrite existing content, and there is no mutation API.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: Record) -> None:
        """Append a single record as one JSON line."""
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(record.model_dump_json() + "\n")

    def append_many(self, records: Iterable[Record]) -> int:
        """Append several records; return the number written."""
        n = 0
        with self.path.open("a", encoding="utf-8") as fh:
            for record in records:
                fh.write(record.model_dump_json() + "\n")
                n += 1
        return n

    def read_raw(self) -> Iterator[dict[str, Any]]:
        """Yield each stored record as a raw dict (no re-validation)."""
        if not self.path.exists():
            return
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if stripped:
                    yield json.loads(stripped)

    def read_where(self, predicate: Callable[[dict[str, Any]], bool]) -> list[dict[str, Any]]:
        """Return all records matching ``predicate``."""
        return [rec for rec in self.read_raw() if predicate(rec)]

    def count(self) -> int:
        """Number of records currently in the store."""
        return sum(1 for _ in self.read_raw())


__all__ = ["RecordStore"]
