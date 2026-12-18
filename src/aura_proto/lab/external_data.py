"""Pinned UCI stress test, kept separate from pilot development and evaluation."""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from aura_proto.lab.data import DEFAULT_SEED, MAX_ROWS, Source, Table, catalog, digest, folds


def registry():
    specs = json.loads(Path(__file__).with_name("holdout.json").read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in specs}
    if len(by_id) != len(specs) or len({s["sha256"] for s in specs}) != len(specs):
        raise ValueError("Duplicate source registration")
    if {d.sha256 for d in catalog().values()} & {s["sha256"] for s in specs}:
        raise ValueError("Exact source overlap with the pilot")
    return by_id


def _check(spec: dict, path: Path):
    with path.open("rb") as src:
        if (
            path.stat().st_size != spec["bytes"]
            or hashlib.file_digest(src, "sha256").hexdigest() != spec["sha256"]
        ):
            raise ValueError(f"UCI {spec['id']} checksum mismatch")


def fetch(spec: dict, directory: Path):
    i = spec["id"]
    url = f"https://archive.ics.uci.edu/static/public/{i}/data.csv"
    if type(i) is not int or spec["url"] != url or not 0 < spec["bytes"] < 135_000_000:
        raise ValueError("Invalid UCI source registration")
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / f"{i}.csv"
    if dest.exists():
        _check(spec, dest)
        return dest
    with urllib.request.urlopen(url, timeout=100) as response:
        data = response.read(spec["bytes"] + 1)
    if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError(f"Downloaded UCI {i} checksum mismatch")
    tmp = dest.with_suffix(".partial")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return dest


def table_for(spec: dict, directory: Path):
    i = spec["id"]
    path = directory / f"{i}.csv"
    _check(spec, path)
    names = spec["encoding"] + spec["imputation"] + spec["numeric"] + spec["categorical"]
    target = spec["target"]
    entity = spec["entity"]
    if len(set(names)) != len(names) or {target, entity}.intersection(names):
        raise ValueError("Predictor registry contains duplicates or reserved fields")
    # Only registered columns are parsed. External URLs are never dereferenced.
    frame = pd.read_csv(
        path,
        encoding="utf-8-sig",
        dtype="string",
        na_filter=False,
        usecols=names + [target] + ([entity] if entity else []),
    )
    if len(frame) != spec["expected"]:
        raise ValueError("Unexpected UCI row count")
    for c in frame:
        col = frame[c].str.strip()
        frame[c] = col.mask(col.isin(["", "?", "NaN", "NaNN"]))
    if frame[target].isna().any():
        raise ValueError("Missing outcome in registered data")
    if entity:
        values = frame.pop(entity)
        if entity == "Domain":
            values = values.str.lower().str.rstrip(".").str.removeprefix("www.")
        if values.isna().any() or values.eq("").any():
            raise ValueError("Missing grouping entity")
        keep = ~values.duplicated(keep="first")
        frame = frame.loc[keep]
        if values[keep].nunique() != len(frame):
            raise ValueError("Entity deduplication failed")
    eligible = len(frame)
    if eligible > MAX_ROWS:
        frame = frame.sample(n=MAX_ROWS, random_state=DEFAULT_SEED).sort_index()
    sample_digest = digest(str(tuple(frame.index.tolist())))
    frame = frame.reset_index(drop=True)
    labels = frame.pop(target)
    if i == 89:
        labels = pd.to_numeric(labels, errors="raise").gt(0)
    y = pd.factorize(labels, sort=True)[0].astype(int)
    if not 2 <= len(set(y)) <= 10:
        raise ValueError("Non-classification outcome in UCI source")
    x = frame[names].copy()
    cats = tuple(spec["encoding"] + spec["categorical"])
    for col in names:
        if col in cats:
            x[col] = x[col].astype(object).where(x[col].notna(), None)
        else:
            x[col] = pd.to_numeric(x[col], errors="raise").astype(float)
            if np.isinf(x[col]).any():
                raise ValueError("Non-finite UCI measurements")
    source = Source(
        i,
        spec["name"],
        f"uci-{i}",
        "external",
        1,
        target,
        spec["url"],
        spec["sha256"],
        (),
        tuple(spec["imputation"]),
    )
    t = Table(source, x, y, cats, spec["expected"])
    info = {
        "id": i,
        "name": spec["name"],
        "sha256": spec["sha256"],
        "reference": spec["reference"],
        "source_rows": spec["expected"],
        "eligible": eligible,
        "entity_removed": spec["expected"] - eligible,
        "sample_sha256": sample_digest,
        "n": len(x),
        "classes": len(set(y)),
        "duplicate_rows": int(x.duplicated().sum()),
        "missing": {c: int(x[c].isna().sum()) for c in spec["imputation"]},
        "encoding": len(spec["encoding"]),
        "imputation": len(spec["imputation"]),
    }
    return t, info


def requests(spec):
    return [(col, task) for task in ("encoding", "imputation") for col in spec[task]]


def audit(t: Table):
    groups = pd.util.hash_pandas_object(t.x, index=False).to_numpy()
    covered = []
    stats = []
    for part in folds(t.x, t.y):
        train = list(part.train)
        test = list(part.test)
        a, b = groups[train], groups[test]
        overlap = len(np.intersect1d(a, b))
        if overlap:
            raise ValueError("A duplicate feature group appears on both sides")
        for name in t.x:
            levels = t.x[name].iloc[train]
            if levels.nunique(dropna=False) == len(set(t.y[train])):
                codes = pd.factorize(levels, use_na_sentinel=False)[0]
                if len(set(zip(codes, t.y[train], strict=True))) == len(set(codes)):
                    raise ValueError("Possible exact recoding of the training outcome")
        covered.extend(test)
        stats.append(
            {
                "fold": part.index,
                "n_train": len(train),
                "n_test": len(test),
                "least_train": int(np.bincount(t.y[train]).min()),
                "least_test": int(np.bincount(t.y[test]).min()),
                "test_digest": digest(str(part.test)),
                "overlap": overlap,
                "training_constants": int(t.x.iloc[train].nunique().le(1).sum()),
            }
        )
    if sorted(covered) != list(range(len(t.x))):
        raise ValueError("Invalid external fold population")
    return stats
