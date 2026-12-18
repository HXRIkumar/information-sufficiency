"""Deterministic seed management.

Every stochastic step draws from a recorded seed (Methodology v1 sec.18). A
:class:`SeedRegistry` derives a stable integer seed for any named stream from a
single base seed, so the whole run is reproducible and the issued seeds are part
of the run's provenance.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Mapping

# 63-bit mask keeps derived seeds within a safe positive range for RNGs.
_SEED_MASK = (1 << 63) - 1


def derive_seed(base: int, name: str) -> int:
    """Deterministically derive a 63-bit seed for ``name`` under ``base``."""
    digest = hashlib.sha256(f"{base}:{name}".encode()).digest()
    return int.from_bytes(digest[:8], "big") & _SEED_MASK


@dataclass
class SeedRegistry:
    """Issues and remembers deterministic seeds for named streams.

    Same ``base`` + same ``name`` always yields the same seed; distinct names
    almost surely yield distinct seeds. Issued seeds are recorded via
    :meth:`issued` for provenance.
    """

    base: int = 0
    _issued: dict[str, int] = field(default_factory=dict)

    def seed_for(self, name: str) -> int:
        """Return (and memoize) the seed for stream ``name``."""
        if name not in self._issued:
            self._issued[name] = derive_seed(self.base, name)
        return self._issued[name]

    def python_rng(self, name: str) -> random.Random:
        """A seeded :class:`random.Random` for stream ``name``."""
        return random.Random(self.seed_for(name))

    def numpy_rng(self, name: str):  # noqa: ANN201 - numpy is an optional dep
        """A seeded numpy Generator for stream ``name`` (numpy optional)."""
        try:
            import numpy as np
        except ImportError as exc:  # pragma: no cover - exercised only without numpy
            raise RuntimeError("numpy is required for numpy_rng but is not installed") from exc
        return np.random.default_rng(self.seed_for(name))

    def issued(self) -> Mapping[str, int]:
        """A copy of all seeds issued so far (for provenance)."""
        return dict(self._issued)


__all__ = ["SeedRegistry", "derive_seed"]
