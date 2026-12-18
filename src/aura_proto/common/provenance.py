"""Provenance helpers: environment capture and code version.

Supports reproducibility (Methodology v1 sec.18): every run can record the
Python version, platform, and installed package versions so results are
reconstructible. This complements the lockfile / pinned dependencies.
"""

from __future__ import annotations

import platform
import sys
from importlib import metadata


def code_version() -> str:
    """Installed package version, or a dev sentinel when not installed."""
    try:
        return metadata.version("aura-proto")
    except metadata.PackageNotFoundError:  # pragma: no cover
        return "0.0.0+dev"


def installed_packages() -> dict[str, str]:
    """Map of installed distribution name -> version, sorted by name."""
    pkgs: dict[str, str] = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"] if dist.metadata else None
        if name:
            pkgs[name] = dist.version
    return dict(sorted(pkgs.items()))


def capture_environment() -> dict[str, object]:
    """Snapshot of the runtime environment for provenance."""
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "code_version": code_version(),
        "packages": installed_packages(),
    }


__all__ = ["capture_environment", "code_version", "installed_packages"]
