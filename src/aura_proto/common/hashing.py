"""Run hashing.

Content-addressed identity for runs and any hashable artifact (Prototype Design
v1 sec.12). The hash is order-independent (keys sorted) so logically identical
configs always produce the same run id, and any change produces a new one.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel


def _canonical(obj: Any) -> Any:
    """Normalize Pydantic models to JSON-mode dicts before serialization."""
    if isinstance(obj, BaseModel):
        return obj.model_dump(mode="json")
    return obj


def content_hash(obj: Any) -> str:
    """Stable SHA-256 hex digest of ``obj``.

    Serialization is canonical: keys sorted, no insignificant whitespace, and a
    ``str`` fallback for non-JSON-native values, so dict ordering never affects
    the result.
    """
    payload = json.dumps(
        _canonical(obj),
        sort_keys=True,
        separators=(",", ":"),
        default=str,
        ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def short_hash(obj: Any, length: int = 12) -> str:
    """First ``length`` hex chars of :func:`content_hash`."""
    if length <= 0:
        raise ValueError("length must be positive")
    return content_hash(obj)[:length]


def run_id(config: Any) -> str:
    """Content-addressed run identifier derived from a config."""
    return short_hash(config)


__all__ = ["content_hash", "run_id", "short_hash"]
