"""Oracle score cache (Oracle Design v1 sec.8, Roadmap E-4) — Phase 4B.

Caching is a *feasibility requirement* (MR1): the downstream evaluation is the
dominant compute cost and is reused across experiments. The cache is
content-addressed and immutable — any change to a keyed input (dataset content,
feature, decision type, candidate set, oracle config, **code version**) yields a
new key, so there is no in-place invalidation (Oracle Design v1 sec.8).

Phase 4B ships an in-memory cache for the expensive per-instance downstream
scores; a persistent flat-file store can wrap the same key scheme later.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from aura_proto.common.hashing import content_hash

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Mapping


class OracleCache:
    """A content-addressed in-memory cache with hit/miss accounting."""

    def __init__(self) -> None:
        self._store: dict[str, Any] = {}
        self.hits = 0
        self.misses = 0

    @staticmethod
    def make_key(parts: Mapping[str, Any]) -> str:
        """Content-addressed key from the keyed inputs (order-independent)."""
        return content_hash(dict(parts))

    def get(self, key: str) -> Any | None:
        """Return the cached value (counting a hit) or ``None`` (counting a miss)."""
        if key in self._store:
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def put(self, key: str, value: Any) -> None:
        self._store[key] = value

    def __contains__(self, key: object) -> bool:
        return key in self._store

    def __len__(self) -> int:
        return len(self._store)


__all__ = ["OracleCache"]
