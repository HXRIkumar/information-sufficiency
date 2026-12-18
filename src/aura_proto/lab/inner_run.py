"""Recompute the high-access comparison on the frozen primary and UCI partitions."""

from __future__ import annotations

import argparse
import hashlib
import math
from pathlib import Path
from statistics import fmean

from aura_proto.lab.data import catalog, folds, read_table
from aura_proto.lab.evidence import ACTIONS, MODELS
from aura_proto.lab.experiment import case_id, environment, read, save
from aura_proto.lab.external_data import registry, requests, table_for
from aura_proto.lab.inner import choose, compare

SETS = ("openml", "uci")
METRICS = ("balanced_accuracy", "macro_f1")


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cases(root: Path):
    pilot = catalog()
    for i, spec in pilot.items():
        if (
            spec.partition == "evaluation"
            and (root / "composed" / "batches" / f"{i}.json").is_file()
        ):
            batches = read(root / "composed" / "batches" / f"{i}.json")["results"]
            if any(r["scope"] == "primary" for r in batches):
                yield "openml", i, root / "records" / "scores" / f"{i}.json"
    for i in registry():
        yield "uci", i, root / "external" / "scores" / f"{i}.json"


def identity(folder, i, path):
    names = ["inner.py", "inner_run.py", "data.py", "external_data.py", "scoring.py", "evidence.py"]
    return {
        "collection": folder,
        "source": i,
        "outer_scores": sha(path),
        "code": {name: sha(Path(__file__).with_name(name)) for name in names},
    }


def match(a, b):
    if not math.isclose(a, b, abs_tol=1e-11, rel_tol=1e-11):
        raise ValueError("Supervised comparison scores do not agree")


def validate(d: dict, known: dict):
    f = d["fold"]
    meta = known.get("info", known)["folds"][f]
    if any(meta[k] != d[k] for k in ["fold", "n_train", "n_test", "test_digest"]):
        raise ValueError("Supervised reference uses a different partition")
    if (
        len(d["folds"]) != 3
        or sum(r["n_test"] for r in d["folds"]) != d["n_train"]
        or any(
            r["overlap"]
            or min(r["least_train"], r["least_test"]) < 1
            or r["n_test"] + r["n_train"] != d["n_train"]
            for r in d["folds"]
        )
    ):
        raise ValueError("Invalid inner split record")
    if d["inner_fits"] != 3 * (1 + 2 * len(d["choices"])):
        raise ValueError("Unexpected number of inner model fits")
    if {r["column"] for r in d["choices"]} != set(d["scores"]) or len(d["choices"]) != len(
        d["scores"]
    ):
        raise ValueError("Unexpected nominated fields")
    for item in d["choices"]:
        kind, c = item["task"], item["column"]
        for a in ACTIONS[kind]:
            values = item["fold_scores"][a]
            if len(values) != 3 or not all(0 <= v <= 1 for v in values):
                raise ValueError("Invalid fold scores")
            match(fmean(values), item["means"][a])
        if item["action"] != choose(kind, item["means"]) or item["default"] != ACTIONS[kind][0]:
            raise ValueError("Invalid supervised selection")
        values = known["cases"][item["id"]]
        for score, action in [(d["scores"][c], item["action"]), (d["default"], item["default"])]:
            if score["n"] != values[action]["n"] or score["n"] != d["n_test"]:
                raise ValueError("Different outer test coverage")
            for m in METRICS:
                match(score[m], values[action][m])
    if d["pipeline"]["n"] != d["n_test"] or not all(0 <= d["pipeline"][m] <= 1 for m in METRICS):
        raise ValueError("Invalid complete test score")


def check(record, source, meta):
    batches = record["batches"]
    if record["identity"] != meta:
        raise ValueError("Different reference inputs or source code")
    if len(batches) != 6 or {(d["fold"], d["model"]) for d in batches} != {
        (k, m) for k in range(3) for m in MODELS
    }:
        raise ValueError("Incomplete outer batches")
    for d in batches:
        validate(d, source)


def run(root, folder, data, external):
    done = 0
    for collection, i, score in cases(root):
        path = folder / collection / f"{i}.json"
        source = read(score)
        meta = identity(collection, i, score)
        if not path.exists():
            if collection == "openml":
                table = read_table(catalog()[i], data)
                tasks = [(c, t) for c, t in table.requests() if t != "transform"]
            else:
                spec = registry()[i]
                table, _ = table_for(spec, external)
                tasks = requests(spec)
            batches = []
            for part in folds(table.x, table.y):
                for model in MODELS:
                    trial = compare(table, part, tasks, model)
                    for d in trial["choices"]:
                        d["id"] = case_id(table, part, d["column"], model)
                    batches.append(trial)
            result = {
                "identity": meta,
                "name": table.source.name,
                "group": table.source.group,
                "batches": batches,
                "environment": environment("scores"),
            }
            check(result, source, meta)
            save(path, result)
        stored = read(path)
        check(stored, source, meta)
        done += 1
        count = sum(d["inner_fits"] for d in stored["batches"])
        print(f"{collection} {i} {stored['name']} · {count} inner fits verified", flush=True)
    if done != 21:
        raise ValueError("Missing reference datasets")


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--root", default=Path("results"), type=Path)
    args.add_argument("--out", default=Path("runs/supervised"), type=Path)
    args.add_argument("--data", default=Path(".aura-data"), type=Path)
    args.add_argument("--external", default=Path(".uci-data"), type=Path)
    opts = args.parse_args()
    run(opts.root, opts.out, opts.data, opts.external)


if __name__ == "__main__":
    main()
