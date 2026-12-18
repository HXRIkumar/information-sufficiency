"""Pinned, reproducible public classification inputs. No fetching during evaluation."""

from __future__ import annotations

import hashlib
import json
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import arff
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

from aura_proto.oracle.leakage import Fold

DEFAULT_SEED = 8173
MAX_ROWS = 3000


@dataclass(frozen=True)
class Source:
    id: int
    name: str
    group: str
    partition: str
    version: int
    target: str
    url: str
    sha256: str
    drop: tuple[str, ...]
    impute: tuple[str, ...]


@dataclass(frozen=True)
class Table:
    source: Source
    x: pd.DataFrame
    y: np.ndarray
    categoricals: tuple[str, ...]
    original_rows: int

    def requests(self, per_task: int = 6) -> list[tuple[str, str]]:
        """Use only declared types and the fixed task registry, never outcomes or profiles."""
        if per_task <= 0:
            raise ValueError("per_task must be positive")
        tasks: dict[str, list[str]] = {}
        for col in self.x:
            task = (
                "encoding"
                if col in self.categoricals
                else "imputation"
                if col in self.source.impute
                else "transform"
            )
            tasks.setdefault(task, []).append(col)
        return [
            (col, task)
            for task, cols in sorted(tasks.items())
            for col in sorted(cols, key=lambda name: digest(f"column:{name}"))[:per_task]
        ]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def catalog() -> dict[int, Source]:
    raw = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))
    for entry in raw:
        for key in ("drop", "impute"):
            entry[key] = tuple(entry[key])
    specs = [Source(**row) for row in raw]
    if len({s.id for s in specs}) != len(specs) or len({s.sha256 for s in specs}) != len(specs):
        raise ValueError("Duplicate dataset ID or content")
    for s in specs:
        if s.partition not in {"development", "evaluation"} or any(
            t.partition != s.partition for t in specs if s.group == t.group
        ):
            raise ValueError("Source group crosses development and evaluation")
    return {s.id: s for s in specs}


def _verify(spec: Source, content: bytes) -> None:
    if hashlib.sha256(content).hexdigest() != spec.sha256:
        raise ValueError(f"Source {spec.id} checksum mismatch. Refusing to use modified data.")


def fetch(spec: Source, cache: Path) -> Path:
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / f"{spec.id}.arff"
    if dest.is_file():
        _verify(spec, dest.read_bytes())
        return dest
    if not spec.url.startswith("https://openml.org/data/v1/download/"):
        raise ValueError("Only pinned OpenML downloads are supported")
    with urllib.request.urlopen(spec.url, timeout=90) as response:
        blob = response.read(32 * 1024 * 1024)
    _verify(spec, blob)
    tmp = dest.with_suffix(".partial")
    tmp.write_bytes(blob)
    tmp.replace(dest)
    return dest


def read_table(spec: Source, cache: Path, max_rows: int = MAX_ROWS) -> Table:
    path = cache / f"{spec.id}.arff"
    if not path.is_file():
        raise FileNotFoundError(f"Run aura fetch --ids {spec.id} before evaluation")
    raw = path.read_bytes()
    _verify(spec, raw)
    data = arff.loads(raw.decode("utf-8"))
    frame = pd.DataFrame(data["data"], columns=[a for a, _ in data["attributes"]])
    if not frame.columns.is_unique or frame[spec.target].isna().any():
        raise ValueError("Ambiguous header or missing target")
    n = len(frame)
    if n > max_rows:
        frame = frame.sample(n=max_rows, random_state=DEFAULT_SEED).sort_index()
    frame = frame.reset_index(drop=True)
    labels = frame.pop(spec.target)
    y = pd.factorize(labels, sort=True)[0].astype(int)
    x = frame.drop(columns=list(spec.drop))
    cats = tuple(a for a, t in data["attributes"] if isinstance(t, list) and a in x)
    for col in x:
        if col in cats:
            x[col] = x[col].map(lambda v: None if pd.isna(v) else str(v))
        else:
            x[col] = pd.to_numeric(x[col], errors="raise").astype(float)
    if set(spec.impute) - (set(x) - set(cats)):
        raise ValueError("Imputation registry disagrees with numeric schema")
    return Table(spec, x, y, cats, n)


def folds(
    x: pd.DataFrame, y: np.ndarray, seed: int = DEFAULT_SEED, n_splits: int = 3
) -> Iterator[Fold]:
    """Keep exact feature duplicates together. No attempt to infer hidden entity IDs."""
    if len(y) != len(x) or len(np.unique(y)) < 2:
        raise ValueError("Expected a classification target with aligned rows")
    group = pd.util.hash_pandas_object(x, index=False).to_numpy()
    grouped = np.unique(group).size < len(x)
    if grouped:
        pairs = StratifiedGroupKFold(n_splits, shuffle=True, random_state=seed).split(x, y, group)
    else:
        pairs = StratifiedKFold(n_splits, shuffle=True, random_state=seed).split(x, y)
    for k, (tr, te) in enumerate(pairs):
        if np.intersect1d(group[tr], group[te]).size:
            raise ValueError("Duplicate feature rows cross folds")
        if set(y[tr]) != set(y) or set(y[te]) != set(y):
            raise ValueError("Every fold must represent all classes")
        yield Fold(k, tuple(tr.tolist()), tuple(te.tolist()))
