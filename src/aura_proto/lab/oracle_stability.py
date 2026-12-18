"""Check how consistently a measured best action stands apart across the three folds.

This is a descriptive read of the held-out scores. It must never be imported by
the action selector. The comparator chooses actions using inner training splits.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from statistics import fmean

from aura_proto.lab.evidence import ACTIONS, MODELS
from aura_proto.lab.experiment import read, save
from aura_proto.lab.inner_run import cases, check, identity, sha
from aura_proto.lab.sufficiency import EPS, TOLERANCES, requests


def acceptable(row: dict, tolerance_pp: float) -> set[str]:
    scores = row["ba"]
    task = row["task"]
    if (
        task not in {"encoding", "imputation"}
        or set(scores) != set(ACTIONS[task])
        or not 0 <= tolerance_pp <= 100
        or not all(0 <= b <= 1 for b in scores.values())
    ):
        raise ValueError("Require three valid candidate scores and a finite gap in pp")
    best = max(scores.values())
    return {a for a, b in scores.items() if 100 * (best - b) <= tolerance_pp + EPS}


def align(rows: Iterable[dict]) -> list[list[dict]]:
    """A field unit fixes the source, task, column and downstream classifier."""
    fields = defaultdict(dict)
    groups = {}
    for r in rows:
        source = r["source"]
        key = (source, r["column"], r["task"], r["model"])
        if groups.setdefault(source, r["group"]) != r["group"]:
            raise ValueError("A source is assigned to two groups")
        if r["fold"] in fields[key] or r["model"] not in MODELS:
            raise ValueError("Duplicate fold or unsupported model")
        fields[key][r["fold"]] = r
    if not fields or any(set(f) != {0, 1, 2} for f in fields.values()):
        raise ValueError("Require three folds per field and classifier")
    return [[f[i] for i in range(3)] for f in fields.values()]


def field_counts(folds: list[dict], tolerance_pp: float) -> dict[str, int]:
    sets = [acceptable(r, tolerance_pp) for r in folds]
    shared = set.intersection(*sets)
    default = ACTIONS[folds[0]["task"]][0]
    if any(r["default"] != default or r["choice"] not in r["ba"] for r in folds):
        raise ValueError("Invalid reference action")
    pairs = [
        (default in allowed, r["choice"] in allowed) for r, allowed in zip(folds, sets, strict=True)
    ]
    return {
        "cases": len(sets),
        "fields": 1,
        "unique": sum(len(a) == 1 for a in sets),
        "two": sum(len(a) == 2 for a in sets),
        "three": sum(len(a) == 3 for a in sets),
        "inner_ok": sum(b for _, b in pairs),
        "default_ok": sum(a for a, _ in pairs),
        "only_inner": sum(b and not a for a, b in pairs),
        "only_default": sum(a and not b for a, b in pairs),
        "shared": int(bool(shared)),
        "always_default": int(default in shared),
        "always_alternative_only": int(bool(shared) and all(default not in a for a in sets)),
        "stable_unique": int(bool(shared) and all(len(a) == 1 for a in sets)),
    }


def summarize(rows: list[dict], tolerance_pp: float) -> dict:
    by_group = defaultdict(lambda: defaultdict(list))
    for folds in align(rows):
        first = folds[0]
        by_group[first["group"]][first["source"]].append(field_counts(folds, tolerance_pp))
    flat = [r for group in by_group.values() for records in group.values() for r in records]
    counts = {k: sum(r[k] for r in flat) for k in flat[0]}
    field_keys = {"shared", "always_default", "always_alternative_only", "stable_unique"}

    def equal_weight(key):
        divisor = 1 if key in field_keys else 3
        return round(
            fmean(
                fmean(fmean(r[key] for r in records) / divisor for records in group.values())
                for group in by_group.values()
            ),
            12,
        )

    return {
        "tolerance_pp": tolerance_pp,
        "groups": len(by_group),
        "sources": sum(len(g) for g in by_group.values()),
        **counts,
        "group_rates": {k: equal_weight(k) for k in counts if k not in {"cases", "fields"}},
    }


def records(root: Path):
    """Link each case to the training-only reference exactly once."""
    pending = {kind: {r["case"]: r for r in rows} for kind, rows in requests(root)}
    result = defaultdict(list)
    for kind, i, score_path in cases(root):
        trial = read(root / "references" / kind / f"{i}.json")
        raw = read(score_path)
        check(trial, raw, identity(kind, i, score_path))
        for batch in trial["batches"]:
            for item in batch["choices"]:
                key = item["id"]
                r = pending[kind].pop(key, None)
                if (
                    r is None
                    or r["source"] != i
                    or r["group"] != trial["group"]
                    or any(r[k] != item[k] for k in ("column", "task"))
                    or any(r[k] != batch[k] for k in ("fold", "model"))
                ):
                    raise ValueError("Misaligned or repeated reference choice")
                scores = raw["cases"][key]
                if set(scores) != set(r["ba"]) or any(
                    scores[a]["balanced_accuracy"] != score or scores[a]["n"] != batch["n_test"]
                    for a, score in r["ba"].items()
                ):
                    raise ValueError("Action scores or test coverage do not agree")
                result[kind].append({**r, "default": item["default"], "choice": item["action"]})
    if any(pending.values()) or {k: len(v) for k, v in result.items()} != {
        "openml": 384,
        "uci": 426,
    }:
        raise ValueError("Incomplete primary population")
    return result


def build(root: Path) -> dict:
    def grid(rows):
        return [summarize(rows, t) for t in TOLERANCES]

    def slices(rows, field):
        return {
            name: grid([r for r in rows if r[field] == name])
            for name in sorted({r[field] for r in rows})
        }

    return {
        "references": sha(root / "references" / "summary.json"),
        "collections": {
            key: {
                "overall": grid(rows),
                "by_model": slices(rows, "model"),
                "by_task": slices(rows, "task"),
            }
            for key, rows in records(root).items()
        },
    }


def verify(root: Path, output: Path) -> dict:
    expected = build(root)
    if read(output) != expected:
        raise ValueError("Recorded stability diagnostics have changed")
    return {
        "oracle_field_classifier_pairs": sum(
            c["overall"][0]["fields"] for c in expected["collections"].values()
        )
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("results"))
    p.add_argument("--out", type=Path, default=Path("runs/oracle-stability.json"))
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.check:
        print(verify(args.root, args.out))
        return
    if args.out.exists():
        raise SystemExit("Choose a fresh output path or use --check.")
    data = build(args.root)
    save(args.out, data)
    print(
        "Collection / gap (pp) / cases / unique / two / three / field-model pairs"
        " / consistent unique / shared / training selection / default"
    )
    for key, collection in data["collections"].items():
        for d in collection["overall"]:
            print(
                key,
                *(
                    d[k]
                    for k in (
                        "tolerance_pp",
                        "cases",
                        "unique",
                        "two",
                        "three",
                        "fields",
                        "stable_unique",
                        "shared",
                        "inner_ok",
                        "default_ok",
                    )
                ),
            )


if __name__ == "__main__":
    main()
