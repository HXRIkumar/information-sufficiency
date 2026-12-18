"""Small, outcome-blind human review sample. No model choices or test scores are read."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from aura_proto.lab.external_data import registry

LABELS = {
    "suitability": ("yes", "no", "unclear"),
    "leakage": ("low", "possible", "high", "unclear"),
}


def key(*items):
    return hashlib.sha256(json.dumps(items, ensure_ascii=False).encode()).hexdigest()


def packet(reviewer: str):
    if reviewer not in ("A", "B"):
        raise ValueError("Choose packet A or B")
    rows = []
    for idx, spec in registry().items():
        candidates = []
        for task in ("encoding", "imputation"):
            ordered = sorted(spec[task], key=lambda col, i=idx, t=task: key("sample-v1", i, t, col))
            candidates.extend((rank, col, task) for rank, col in enumerate(ordered))
        for _, col, task in sorted(candidates)[:2]:
            target = "Any common flare" if idx == 89 else spec["target"]
            rows.append(
                {
                    "item": "F-" + key(idx, col, task)[:10],
                    "packet": reviewer,
                    "source": spec["name"],
                    "uci_page": spec["reference"],
                    "target": target,
                    "field": col,
                    "task": task,
                    "suitability": "",
                    "leakage": "",
                    "note": "",
                }
            )
    return sorted(rows, key=lambda v: key("review-order-v1", reviewer, v["item"]))


def write_packets(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    if any((folder / f"reviewer-{r}.csv").exists() for r in ("A", "B")):
        raise FileExistsError("Use a new directory to preserve existing reviews")
    for r in ("A", "B"):
        rows = packet(r)
        with (folder / f"reviewer-{r}.csv").open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def load_labels(path: Path, r: str):
    expected = {v["item"]: v for v in packet(r)}
    indexed = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(next(iter(expected.values()))):
            raise ValueError("Retain the original packet headers")
        for row in reader:
            item = row["item"]
            if item in indexed or item not in expected or None in row:
                raise ValueError("Duplicate or unfamiliar field")
            for c, val in expected[item].items():
                if c not in (*LABELS, "note") and row[c] != val:
                    raise ValueError("Identity, task, source or reviewer packet changed")
            votes = {}
            for col, allowed in LABELS.items():
                label = (row[col] or "").strip().lower()
                if label not in allowed:
                    raise ValueError(f"Incomplete or invalid {col} label at {item}")
                votes[col] = label
            indexed[item] = votes
    if indexed.keys() != expected.keys():
        raise ValueError("Incomplete reviewer packet")
    return indexed


def agreement(a: list[str], b: list[str]):
    if not a or len(a) != len(b):
        raise ValueError("Need equal, nonempty, paired label lists")
    n = len(a)
    ca, cb = Counter(a), Counter(b)
    same = sum(x == y for x, y in zip(a, b, strict=True))
    chance = sum(v * cb[k] for k, v in ca.items())
    return {
        "n": n,
        "matches": same,
        "observed": same / n,
        "expected": chance / n**2,
        "kappa": (same * n - chance) / (n * n - chance) if chance < n * n else None,
        "counts_A": dict(ca),
        "counts_B": dict(cb),
    }


def compare(a: Path, b: Path):
    left, right = load_labels(a, "A"), load_labels(b, "B")
    items = sorted(left)
    result = {
        k: agreement([left[i][k] for i in items], [right[i][k] for i in items]) for k in LABELS
    }
    result["resolve"] = [
        i
        for i in items
        if left[i] != right[i] or left[i]["suitability"] != "yes" or left[i]["leakage"] != "low"
    ]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    generate = sub.add_parser("generate")
    generate.add_argument("path", type=Path)
    evaluate = sub.add_parser("compare")
    evaluate.add_argument("A", type=Path)
    evaluate.add_argument("B", type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        write_packets(args.path)
    else:
        print(json.dumps(compare(args.A, args.B), indent=2, allow_nan=False))
