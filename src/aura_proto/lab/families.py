"""Register additional families without altering the recorded public-1 model code."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from threadpoolctl import threadpool_limits

from aura_proto.lab.agent import LocalVoter, models, verify_model
from aura_proto.lab.data import catalog, read_table
from aura_proto.lab.experiment import PROTOCOL, collect, read, run_source, save, signature


def registry():
    extra = json.loads(Path(__file__).with_name("replication.json").read_bytes())
    return {**models(), **extra}


def verify_files(folder: Path, key: str, files: dict | None = None):
    if key in models():
        return verify_model(folder, key)
    for name, values in (files or registry()[key]["files"]).items():
        path = folder / name
        if not path.is_file() or path.stat().st_size != values["size"]:
            raise ValueError(f"Missing or incomplete {name}. Run aura model {key}.")
        if values["sha256"]:
            with path.open("rb") as f:
                good = hashlib.file_digest(f, "sha256").hexdigest() == values["sha256"]
        else:
            prefix = f"blob {values['size']}\0".encode()
            good = hashlib.sha1(prefix + path.read_bytes()).hexdigest() == values["git_blob"]
        if not good:
            raise ValueError(f"Model file checksum mismatch for {name}")


def family_signature(key: str):
    if key in models() or key == "scores":
        return signature(key)
    if key not in registry():
        raise ValueError("Unregistered model")
    files = [Path(__file__), Path(__file__).with_name("replication.json")]
    return hashlib.sha256(
        signature(key).encode() + b"".join(p.read_bytes() for p in files)
    ).hexdigest()


class SupplementaryVoter(LocalVoter):
    """Reuse the exact next-token scoring, template flags, cache and choice rotations."""

    def __init__(self, key: str, root: Path, cache: Path):
        spec = registry()[key]
        self.name = key
        self.folder = root / spec["id"].split("/")[-1]
        verify_files(self.folder, key)
        import mlx.core as mx
        from mlx_lm import load

        self.mx = mx
        self.model, self.tokenizer = load(str(self.folder))
        options = [self.tokenizer.encode(a, add_special_tokens=False) for a in "ABC"]
        if any(len(ids) != 1 for ids in options) or len({ids[0] for ids in options}) != 3:
            raise ValueError("Each option must be a distinct single token")
        self.indices = mx.array([ids[0] for ids in options])
        self.revision = spec["revision"]
        self.computed = self.cache_hits = self.input_tokens = 0
        self.seconds = 0.0
        cache.parent.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(cache)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS votes "
            "(id TEXT PRIMARY KEY, answer TEXT, tokens INTEGER, seconds REAL)"
        )


def open_voter(key: str, root: Path, cache: Path):
    klass = LocalVoter if key in models() else SupplementaryVoter
    return klass(key, root, cache)


def collect_family(kind: str, ids: list[int], root: Path, data: Path, model_dir: Path):
    if kind in models() or kind == "scores":
        return collect(kind, ids, root, data, model_dir)
    specs = catalog()
    code = family_signature(kind)
    voter = None
    try:
        with threadpool_limits(limits=1):
            for i in ids:
                file = root / kind / f"{i}.json"
                if file.exists():
                    record = read(file)
                    if (
                        record["code"],
                        record["kind"],
                        record["source"]["id"],
                        record["protocol"],
                    ) != (code, kind, i, PROTOCOL):
                        raise ValueError("Incompatible record. Choose a fresh output folder.")
                    print(f"{kind} {i} verified existing record", flush=True)
                    continue
                if voter is None:
                    voter = open_voter(kind, model_dir, root / f"{kind}.sqlite3")
                table = read_table(specs[i], data)
                result = run_source(table, kind, voter)
                result["code"] = code
                save(file, result)
                print(
                    kind,
                    i,
                    table.source.name,
                    len(result["cases"]),
                    "decisions",
                    round(result["seconds"], 2),
                    "s",
                    flush=True,
                )
    finally:
        if voter:
            voter.close()
