"""Independent, standard-library replay of the 25% allocation using the public CSVs.

Run from any directory with Python 3.11+. The frozen policy, fitted models and
training data are deliberately not imported. This is an arithmetic audit of
published choices and scores, not a new estimate on independent observations.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean


def sha(path: Path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_package(root: Path):
    root = root.resolve()
    records = set()
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        path = (root / relative).resolve()
        if Path(relative).is_absolute() or not path.is_relative_to(root) or path in records:
            raise ValueError(f"Invalid manifest entry: {relative}")
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"Missing or modified file: {relative}")
        records.add(path)
    if not records:
        raise ValueError("The package manifest is empty.")
    return len(records)


def rows(path: Path):
    with path.open(encoding="utf-8", newline="") as fp:
        return list(csv.DictReader(fp))


def match(value, ref, what):
    if not math.isclose(float(value), float(ref), abs_tol=1e-11, rel_tol=1e-11):
        raise ValueError(f"{what} differs: {value} vs {ref}")


def replay(records: list[dict], comparisons: dict, effects: dict):
    batch = defaultdict(list)
    if len({r["case_id"] for r in records}) != len(records):
        raise ValueError("Duplicate case identifier")
    for r in records:
        batch[r["openml_id"], r["model"], r["fold"]].append(r)
    groups = defaultdict(lambda: defaultdict(list))
    inspected, better, worse = 0, 0, 0
    for values in batch.values():
        n = len(values)
        k = n // 4
        order = sorted(
            values,
            key=lambda r: (
                -float(r["predicted_pp"]),
                hashlib.sha256(("aura-tie-8173:" + r["case_id"]).encode()).digest(),
            ),
        )
        for j, r in enumerate(order):
            take = j < k
            if int(r["inspected"]) != int(take):
                raise ValueError(f"Incorrect ranking at {r['case_id']}")
            if r["action_at_25"] != r["summary_action" if take else "schema_action"]:
                raise ValueError(f"Incorrect action at {r['case_id']}")
            old, new = float(r["schema_BA"]), float(r["summary_BA"])
            change = new - old
            if not (0 <= old <= 1 and 0 <= new <= 1):
                raise ValueError("Invalid classification score")
            match(change * 100, r["gain_pp"], "Utility difference")
            inspected += int(take)
            better += int(take and change > 1e-11)
            worse += int(take and change < -1e-11)
            groups[r["source_group"]][r["openml_id"]].append(
                (new if take else old, old + (k / n) * change, old, new)
            )
    scores = {}
    by_group = {}
    for i, name in enumerate(("gain", "random", "schema", "always")):
        means = {
            g: fmean(fmean(v[i] for v in points) for points in datasets.values())
            for g, datasets in groups.items()
        }
        scores[name] = fmean(means.values())
        match(scores[name], comparisons[name]["balanced_accuracy"], name)
        match(len(records), comparisons[name]["n"], "Population")
        by_group[name] = means
    for label in groups:
        match(
            100 * (by_group["gain"][label] - by_group["random"][label]),
            effects[label],
            "Group " + label,
        )
    for name in ("gain", "random"):
        match(inspected, comparisons[name]["inspections"], "Inspection count")
    if set(groups) != set(effects):
        raise ValueError("Group membership mismatch")
    return {
        **scores,
        "n": len(records),
        "inspections": inspected,
        "group_count": len(groups),
        "batches": len(batch),
        "better": better,
        "worse": worse,
        "tie": inspected - better - worse,
        "effect_pp": 100 * (scores["gain"] - scores["random"]),
    }


def verify_scores(root: Path):
    path = root / "results" / "pilot"
    hashes = json.loads((path / "checksums.json").read_text(encoding="utf-8"))
    for name in ("actions.csv", "comparisons.csv", "effects.csv", "study.json"):
        if sha(path / name) != hashes[name]:
            raise ValueError(f"Checksum mismatch for {name}")
    actions = defaultdict(list)
    for r in rows(path / "actions.csv"):
        actions[r["agent"], r["scope"]].append(r)
    comparisons = defaultdict(dict)
    for r in rows(path / "comparisons.csv"):
        if float(r["budget"]) == 0.25:
            comparisons[r["agent"], r["scope"]][r["policy"]] = r
    effects = defaultdict(dict)
    for r in rows(path / "effects.csv"):
        if float(r["budget"]) == 0.25:
            effects[r["agent"], r["scope"]][r["source_group"]] = r["gain_policy_minus_random_pp"]
    expected = {
        (a, s) for a in ("large", "small", "granite", "portable") for s in ("primary", "extended")
    }
    if not set(actions) == set(comparisons) == set(effects) == expected:
        raise ValueError("Missing agent or scope")
    return {k: replay(actions[k], comparisons[k], effects[k]) for k in sorted(actions)}


def verify_external(root: Path):
    folder = root / "results" / "external"
    s = json.loads((folder / "summary.json").read_bytes())["record"]
    if s["study"] != sha(root / "results" / "pilot" / "study.json"):
        raise ValueError("Wrong parent study")
    actions = rows(folder / "actions.csv")
    effects = rows(folder / "effects.csv")
    evaluated = {}
    for agent, summary in s["studies"].items():
        published = summary["single"]
        records = []
        for r in actions:
            if r["agent"] != agent:
                continue
            records.append(
                {
                    "case_id": r["id"],
                    "openml_id": r["uci_id"],
                    "model": r["model"],
                    "source_group": "uci-" + r["uci_id"],
                    "fold": r["fold"],
                    "predicted_pp": r["predicted_pp"],
                    "inspected": r["inspected"],
                    "action_at_25": r["selected"],
                    "schema_action": r["schema"],
                    "summary_action": r["summary"],
                    "schema_BA": r["schema_ba"],
                    "summary_BA": r["summary_ba"],
                    "gain_pp": r["observed_gain_pp"],
                }
            )
        comparisons = {
            k: {**v, "n": summary["n"], "inspections": summary["inspections"]}
            for k, v in published["policies"].items()
        }
        grouped = {
            "uci-" + r["uci_id"]: r["effect_pp"]
            for r in effects
            if r["agent"] == agent and r["endpoint"] == "single"
        }
        check = replay(records, comparisons, grouped)
        if check["n"] != 426 or check["group_count"] != 12 or check["inspections"] != 84:
            raise ValueError("Holdout differs from the analysis plan")
        match(check["effect_pp"], published["effect_pp"], "External effect")
        evaluated[agent, "UCI"] = check
    if len(evaluated) != 4 or len(actions) != 1704 or len(effects) != 96:
        raise ValueError("External CSV population mismatch")
    return evaluated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--scores-only",
        action="store_true",
        help="Verify study data and replay the decisions without the full ZIP manifest.",
    )
    args = parser.parse_args()
    if not args.scores_only:
        print(f"Verified {check_package(args.root)} files against SHA256SUMS.")
    scores = {**verify_scores(args.root), **verify_external(args.root)}
    print("Decision model / scope    Inspected   Router BA    Random BA   Change (pp)")
    for (agent, scope), s in scores.items():
        used = f"{s['inspections']}/{s['n']}"
        print(
            f"{agent:10}{scope:11} {used:>11} {s['gain']:>11.4%} "
            f"{s['random']:>11.4%} {s['effect_pp']:>12.5f}"
        )
    main = scores["large", "primary"]
    print(
        f"Qwen3 4B OpenML primary vs first choice: {main['better']} better, {main['worse']} worse, "
        f"{main['tie']} unchanged in {main['group_count']} source groups."
    )
    print("All 25% learned rankings, random baselines and single-column group effects agree.")


if __name__ == "__main__":
    main()
