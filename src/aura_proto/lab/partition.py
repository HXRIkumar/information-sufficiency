"""Matched-size random splits for retrospective action sufficiency."""

from __future__ import annotations

import argparse
import math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import fmean

from aura_proto.lab.experiment import read, save
from aura_proto.lab.inner_run import match, sha
from aura_proto.lab.sufficiency import EPS, TOLERANCES, assess, key, requests


def expectation(losses, sizes, tolerance):
    """Exact expected sum for a uniform labelled partition of the given sizes."""
    if (
        not sizes
        or any(type(x) is not int or x < 1 for x in sizes)
        or sum(sizes) != len(losses)
        or any(math.comb(len(losses), s) > 100000 for s in sizes)
    ):
        raise ValueError("Invalid or too large a partition")
    means = {"misses": 0.0, "total_pp": 0.0}
    for size, count in Counter(sizes).items():
        values = [assess(group, tolerance) for group in combinations(losses, size)]
        for metric in means:
            means[metric] += count * fmean(x[metric] for x in values)
    return means


def compute(rows, view, tolerance, observed, initial):
    cells = defaultdict(list)
    for r in rows:
        cells[(*key(r, "schema"), r["fold"])].append(r)
    grouped = defaultdict(lambda: defaultdict(list))
    for items in cells.values():
        sizes = list(Counter(key(r, view) for r in items).values())
        first = items[0]
        expected = expectation([v["loss"] for v in items], sizes, tolerance)
        grouped[first["group"]][first["source"]].append({**expected, "n": len(items)})

    def mean(metric):
        return fmean(
            fmean(
                math.fsum(x[metric] for x in source) / sum(x["n"] for x in source)
                for source in group.values()
            )
            for group in grouped.values()
        )

    total = math.fsum(
        x["misses"] for group in grouped.values() for source in group.values() for x in source
    )
    rate = mean("misses")
    loss = mean("total_pp")
    if total > initial["misses"] + EPS or rate > initial["minimum_rate"] + EPS:
        raise ValueError("Random refinement increases optimistic minimum")
    return {
        "expected_misses": total,
        "expected_rate": rate,
        "expected_loss_pp": loss,
        "misses_saved": total - observed["misses"],
        "rate_saved_pp": 100 * (rate - observed["minimum_rate"]),
        "loss_saved_pp": loss - observed["minimum_average_loss_pp"],
    }


def build(root):
    base = root / "diagnostics" / "sufficiency.json"
    source = read(base)
    out = {}
    for k, rows in requests(root):
        grid = source["collections"][k]["grid"]
        out[k] = []
        for t, g in zip(TOLERANCES, grid, strict=True):
            match(t, g["tolerance_pp"])
            out[k].append(
                {
                    "tolerance_pp": t,
                    **{v: compute(rows, v, t, g[v], g["schema"]) for v in ["flag", "profile"]},
                }
            )
    return {"sufficiency": sha(base), "collections": out}


def verify(root, folder):
    actual = read(folder)
    expected = build(root)
    if actual["sufficiency"] != expected["sufficiency"] or set(actual) != set(expected):
        raise ValueError("Mismatched control inputs")
    if set(actual["collections"]) != set(expected["collections"]):
        raise ValueError("Missing collection")
    count = 0
    for k, grid in expected["collections"].items():
        for a, b in zip(grid, actual["collections"][k], strict=True):
            if set(a) != set(b):
                raise ValueError("Changed partition contrast")
            match(a["tolerance_pp"], b["tolerance_pp"])
            for v in ("flag", "profile"):
                if a[v].keys() != b[v].keys():
                    raise ValueError("Changed partition measurements")
                count += 1
                for metric in a[v]:
                    match(a[v][metric], b[v][metric])
    return {"matched_partition_checks": count}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("results"))
    parser.add_argument("--out", type=Path, default=Path("runs/partition.json"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        print(verify(args.root, args.out))
        return
    if args.out.exists():
        raise SystemExit("Choose an unused path or --check.")
    outcome = build(args.root)
    save(args.out, outcome)
    for k, grid in outcome["collections"].items():
        for d in grid:
            print(
                k,
                d["tolerance_pp"],
                "flag, profile (expected misses, rate saved in pp)",
                *[
                    (round(d[z]["expected_misses"], 4), round(d[z]["rate_saved_pp"], 4))
                    for z in ("flag", "profile")
                ],
            )


if __name__ == "__main__":
    main()
