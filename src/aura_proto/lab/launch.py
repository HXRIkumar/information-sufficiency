"""Cross-platform local start after installing the web dependencies."""

import os
import socket
from pathlib import Path

from aura_proto.lab.web import serve


def find_port(preferred: int = 8765) -> int:
    """Choose a free IPv4 loopback port without opening a network service."""
    for port in (preferred, 0):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return sock.getsockname()[1]
            except OSError:
                continue
    raise OSError("No local port is available. Close other lab windows and retry.")


def main():
    port = find_port()
    folder = Path("results/pilot")
    if not (folder / "checksums.json").is_file():
        raise SystemExit("Missing results. Extract the entire project before launching.")
    print("Information Sufficiency is opening on this computer.", flush=True)
    print(f"If no browser appears, visit http://127.0.0.1:{port}/", flush=True)
    print("Keep this window open during use. Press Ctrl+C to stop.", flush=True)
    serve(folder, port, os.environ.get("AURA_HEADLESS") != "1", True)


if __name__ == "__main__":
    main()
