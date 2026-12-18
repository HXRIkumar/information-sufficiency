"""Exact compatibility checks for overlapping sets of acceptable actions.

This diagnostic is exclusively retrospective. It cannot feed the decision policy.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from statistics import fmean

from aura_proto.lab.bundle import load_report
from aura_proto.lab.evidence import ACTIONS
from aura_proto.lab.experiment import read, save
from aura_proto.lab.external_collect import AGENTS
from aura_proto.lab.external_compose import load_state, prepare, sources
from aura_proto.lab.external_data import registry
from aura_proto.lab.inner_run import sha
from aura_proto.lab.metadata import flag

EPS = 1e-10
TOLERANCES = (0.0, 0.1, 0.5, 1.0)
VIEWS = ("schema", "flag", "profile")


def assess(losses: list[dict], tolerance: float) -> dict:
    """Best common action per criterion. All input costs are percentage points."""
    if not losses or not 0 <= tolerance <= 100 or not losses[0]:
        raise ValueError("Supply a loss table and valid tolerance")
    actions = losses[0].keys()
    if any(r.keys() != actions or not all(0 <= v <= 100 for v in r.values()) for r in losses):
        raise ValueError("Every case must score the same actions with finite nonnegative gaps")
    return {
        "misses": min(sum(r[a] > tolerance + EPS for r in losses) for a in actions),
        "total_pp": min(math.fsum(r[a] for r in losses) for a in actions),
        "worst_pp": min(max(r[a] for r in losses) for a in actions),
    }


def persistence(folds: list[list[dict]]) -> float:
    """Each action needs a fixed witness that fails in every fold."""
    if len(folds) != 3 or not folds[0] or len({len(f) for f in folds}) != 1:
        raise ValueError("Expected the same fields across all three folds")
    assess([r for part in folds for r in part], 0.5)
    return min(max(min(f[i][a] for f in folds) for i in range(len(folds[0]))) for a in folds[0][0])


def requests(root: Path):
    """Ensure all models saw the same cases, profiles and three downstream scores."""
    pilot = load_report(root / "pilot")["studies"]
    state, studies, flags = load_state(root)
    raw = defaultdict(lambda: defaultdict(dict))

    def consume(collection, model, rows):
        for r in rows:
            values = {
                k: r[k]
                for k in (
                    "source",
                    "fold",
                    "model",
                    "column",
                    "group",
                    "request",
                    "profile",
                    "task",
                    "ba",
                )
            }
            if set(values["ba"]) != set(ACTIONS[r["task"]]):
                raise ValueError("A candidate is missing")
            if model in raw[collection][r["id"]]:
                raise ValueError("Repeated observation")
            raw[collection][r["id"]][model] = values

    for name in AGENTS:
        consume("openml", name, pilot[name]["primary"]["rows"])
    for spec in registry().values():
        scores, votes, _ = sources(root / "external", spec, state)
        for (_, _, name), (rows, _) in prepare(spec, scores, votes, studies, flags).items():
            consume("uci", name, rows)
    for collection, data in raw.items():
        observed = []
        for key, model_rows in sorted(data.items()):
            if set(model_rows) != set(AGENTS) or any(
                r != model_rows["large"] for r in model_rows.values()
            ):
                raise ValueError("Misaligned data between models")
            row = model_rows["large"]
            best = max(row["ba"].values())
            loss = {a: 100 * (best - b) for a, b in row["ba"].items()}
            observed.append({"case": key, "loss": loss, **row})
        yield collection, observed


def key(r: dict, view: str):
    request = r["request"]
    base = (r["source"], r["model"], r["task"], request["tag"])
    if view == "schema":
        return base
    if view == "flag":
        return (*base, flag(r["task"], r["profile"]))
    if view != "profile":
        raise ValueError("Unknown evidence view")
    return (*base, json.dumps(r["profile"], sort_keys=True))


def pool(rows: list[dict], view: str, tolerance: float):
    cells = defaultdict(list)
    for r in rows:
        cells[(*key(r, view), r["fold"])].append(r)
    totals = defaultdict(int)
    by_group = defaultdict(lambda: defaultdict(list))
    for group in cells.values():
        n = len(group)
        first = group[0]
        measure = assess([r["loss"] for r in group], tolerance)
        failures = measure["misses"]
        totals["singletons"] += int(n == 1)
        totals["conflicts"] += int(failures > 0)
        totals["cases_in_conflicts"] += n * int(failures > 0)
        totals["misses"] += failures
        by_group[first["group"]][first["source"]].append((failures, measure["total_pp"], n))

    def standardized(idx):
        return fmean(
            fmean(
                math.fsum(v[idx] for v in sample) / sum(v[2] for v in sample)
                for sample in series.values()
            )
            for series in by_group.values()
        )

    return {
        **totals,
        "cells": len(cells),
        "cases": len(rows),
        "groups": len(by_group),
        "minimum_rate": standardized(0),
        "minimum_average_loss_pp": standardized(1),
    }


def stability(rows):
    out = []

    def sortby(r):
        return key(r, "schema")

    for group, series in groupby(sorted(rows, key=sortby), key=sortby):
        source, model, task, tag = group
        items = list(series)
        fields = sorted({r["column"] for r in items})
        index = {(r["fold"], r["column"]): r["loss"] for r in items}
        if len(index) != len(items) or len(items) != 3 * len(fields):
            raise ValueError("Repeated or missing folds")
        aligned = [[index[j, c] for c in fields] for j in range(3)]
        out.append(
            {
                "source": source,
                "model": model,
                "task": task,
                "tag": tag,
                "fields": fields,
                "gap_pp": persistence(aligned),
                "by_fold_pp": aligned,
            }
        )
    return out


def summarize(rows):
    repeated = stability(rows)
    stages = []
    for tol in TOLERANCES:
        choices = {v: pool(rows, v, tol) for v in VIEWS}
        for refined in ("flag", "profile"):
            for k in ("misses", "cases_in_conflicts", "minimum_rate", "minimum_average_loss_pp"):
                if choices[refined][k] > choices["schema"][k] + EPS:
                    raise ValueError("Refinement increased a minimum")
        stages.append(
            {
                "tolerance_pp": tol,
                **choices,
                "persistent": sum(g["gap_pp"] > tol + EPS for g in repeated),
            }
        )
    return {
        "rows": len(rows),
        "aligned_cells": len(repeated),
        "aligned_shared": sum(len(g["fields"]) > 1 for g in repeated),
        "example": max(repeated, key=lambda g: g["gap_pp"]),
        "grid": stages,
    }


def build(root):
    results = {k: summarize(v) for k, v in requests(root)}
    if {name: z["rows"] for name, z in results.items()} != {"openml": 384, "uci": 426}:
        raise ValueError("Unexpected sufficiency sample")
    return {
        "study": sha(root / "pilot" / "study.json"),
        "external": sha(root / "external" / "summary.json"),
        "collections": results,
    }


def verify(root, output):
    expected = build(root)
    if read(output) != expected:
        raise ValueError("Sufficiency analysis differs from recorded evidence")
    return {"sufficiency_cases": sum(r["rows"] for r in expected["collections"].values())}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("results"))
    p.add_argument("--out", type=Path, default=Path("runs/sufficiency.json"))
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.check:
        print(verify(args.root, args.out))
        return
    if args.out.exists():
        raise SystemExit("Choose a new output path or use --check.")
    data = build(args.root)
    save(args.out, data)
    for k, d in data["collections"].items():
        print(k, d["rows"], d["aligned_cells"], d["aligned_shared"])
        for z in d["grid"]:
            print(
                z["tolerance_pp"],
                z["persistent"],
                *[
                    (
                        z[v]["conflicts"],
                        z[v]["cases_in_conflicts"],
                        z[v]["misses"],
                        z[v]["cells"],
                        z[v]["singletons"],
                        round(z[v]["minimum_rate"], 4),
                    )
                    for v in VIEWS
                ],
            )
        print({k: v for k, v in d["example"].items() if k != "by_fold_pp"})


if __name__ == "__main__":
    main()
