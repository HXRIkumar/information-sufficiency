#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONPATH="$PWD/src"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1
export PYTHONNOUSERSITE=1
on_error() {
  echo "Could not start the local workbench. Open Information-Sufficiency.html for the offline viewer."
  echo "See README.md for installation and verification."
  if [ -t 0 ]; then read -r -p "Press Return to close." || true; fi
}
trap on_error ERR
if [ ! -x .venv/bin/python ] || ! .venv/bin/python -c 'import sklearn, arff, fastapi, uvicorn, pandas' 2>/dev/null; then
  echo "Preparing an isolated local Python environment. First use needs internet access."
  if command -v uv >/dev/null 2>&1; then
    uv sync --frozen --inexact --extra web --python 3.12
  else
    selected=""
    for executable in python3.12 python3.13 python3.11 python3; do
      if command -v "$executable" >/dev/null && "$executable" -c 'import sys; sys.exit(sys.version_info < (3,11))'; then
        selected="$executable"
        break
      fi
    done
    if [ -z "$selected" ]; then
      echo "Install Python 3.12 or uv, then launch again."
      on_error
      exit 1
    fi
    "$selected" -m venv .venv
    .venv/bin/python -m pip install ".[web]"
  fi
fi
.venv/bin/python -m aura_proto.lab.launch || {
  status=$?
  case "$status" in
    130|143) exit 0 ;;  # Normal shutdown by Ctrl+C or a process manager
    *) on_error; exit "$status" ;;
  esac
}
