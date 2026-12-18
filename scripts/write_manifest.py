"""Write a checksum manifest for the staged Git release, excluding itself."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    if git("diff", "--name-only", "--", ".", ":(exclude)SHA256SUMS"):
        raise SystemExit("Stage your intended changes before preparing release hashes.")
    files = sorted(
        p.decode("utf-8") for p in git("ls-files", "-z").split(b"\0") if p and p != b"SHA256SUMS"
    )
    if not files:
        raise SystemExit("The release contains no tracked files.")
    lines = []
    for name in files:
        p = Path(name)
        if (
            p.is_absolute()
            or ".." in p.parts
            or not (ROOT / p).is_file()
            or (ROOT / p).is_symlink()
            or "\n" in name
            or "\r" in name
            or name.startswith("runs/")
            and name != "runs/.gitkeep"
            or set(p.parts) & {".git", ".env", ".venv", ".local-models", ".aura-data", ".uci-data"}
            or p.suffix in (".db", ".log", ".sqlite3", ".pem", ".key", ".partial")
        ):
            raise ValueError(f"Unexpected release path {name}")
        with (ROOT / p).open("rb") as fp:
            token = hashlib.file_digest(fp, "sha256").hexdigest()
        lines.append(f"{token}  {name}\n")
    (ROOT / "SHA256SUMS").write_text("".join(lines), encoding="utf-8", newline="\n")
    print(f"Prepared {len(lines)} file hashes. Stage SHA256SUMS before the release commit.")


if __name__ == "__main__":
    main()
