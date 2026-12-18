"""Exercise the actual macOS/Linux wrapper with a stand-in for the installed server."""

import shutil
import subprocess
from pathlib import Path

import pytest

LAUNCHER = Path(__file__).resolve().parents[2] / "Start Information Sufficiency.command"


@pytest.mark.skipif(not shutil.which("bash"), reason="Requires a POSIX shell")
@pytest.mark.parametrize("status", [0, 130, 143, 1])
def test_wrapper_distinguishes_interrupt_from_failed_start(tmp_path, status):
    root = tmp_path / "workbench with spaces"
    python = root / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(
        '#!/bin/sh\nif [ "$1" = "-c" ]; then exit 0; fi\n'
        '[ "$2" = "aura_proto.lab.launch" ] || exit 42\n'
        f"exit {status}\n"
    )
    python.chmod(0o755)
    launch = shutil.copy(LAUNCHER, root)
    result = subprocess.run(
        ["bash", str(launch)],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == (1 if status == 1 else 0)
    assert ("Could not start" in result.stdout) == (status == 1)
