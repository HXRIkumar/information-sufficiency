"""AURA research-track prototype.

Minimal scientific instrument for the information-sufficiency study.
Governed by the frozen specifications (Research/Methodology/Experiment/Prototype/Oracle).
Sprint 0 implements the ``common`` foundation only; all research modules are
placeholders to be implemented in later sprints (see Implementation Roadmap v1).
"""

from importlib import metadata as _metadata

try:
    __version__ = _metadata.version("aura-proto")
except _metadata.PackageNotFoundError:  # pragma: no cover
    __version__ = "0.0.0+dev"
