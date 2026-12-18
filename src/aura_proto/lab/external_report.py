"""Recompute the UCI report from saved decisions and counterfactual scores only."""

from __future__ import annotations

import argparse
import csv
import io
import math
from collections import Counter, defaultdict
from pathlib import Path

from aura_proto.lab.analysis import diagnostic, difference
from aura_proto.lab.composed import METRICS, allocations
from aura_proto.lab.diagnostics import audit
from aura_proto.lab.experiment import read, save
from aura_proto.lab.external_analysis import CAP, report_outcome, single_scores
from aura_proto.lab.external_collect import AGENTS, METADATA, PILOT, REGISTRY
from aura_proto.lab.external_compose import load_state, prepare, sources
from aura_proto.lab.external_data import registry
from aura_proto.lab.metadata import flag
from aura_proto.lab.selective import bound, summarize_screen
from aura_proto.lab.stopping import flexible


def _match(a, b, label):
    if not math.isclose(a, b, rel_tol=0, abs_tol=1e-12):
        raise ValueError("External measurement mismatch in " + label)


def verify_batch(saved, rows, plans):
    if [r["column"] for r in rows] != saved["columns"] or saved["group"] != rows[0]["group"]:
        raise ValueError("Mismatched UCI columns")
    if {k: list(v) for k, v in plans.items()} != saved["actions"]:
        raise ValueError("Pipeline differs from recomputed decisions")
    n = len(rows)
    k = n // 4
    take = [r for r in rows if r["rank"]["gain"] <= k]
    if saved["selected"] != [r["id"] for r in take] or saved["cost"]["inspections"] != k:
        raise ValueError("Wrong inspection allocation")
    for metric, kw in [("calls", "calls"), ("tokens", "input_tokens")]:
        cost = sum(r["schema"][metric] for r in rows) + sum(r["summary"][metric] for r in take)
        if saved["cost"][kw] != cost:
            raise ValueError("Wrong cost for UCI gate")
    entries = saved["plans"]
    indexed = {tuple(r["actions"]): r for r in entries}
    counts = Counter({key: r["multiplicity"] for key, r in indexed.items()})
    if (
        len(indexed) != len(entries)
        or counts != allocations(rows, CAP)
        or any(n <= 0 for n in counts.values())
        or sum(counts.values()) != saved["allocations"]
    ):
        raise ValueError("Incomplete action plans or incorrect multiplicities")
    scored = saved["policies"]
    if set(scored) != set(plans) | {"hindsight", "random"}:
        raise ValueError("Mismatched plans in pipeline results")
    for metric in METRICS:
        for r in entries + list(scored.values()):
            if not 0 <= r[metric] <= 1:
                raise ValueError("Invalid numeric outcome")
        prob = math.fsum(r[metric] * r["multiplicity"] for r in entries) / saved["allocations"]
        _match(prob, scored["random"][metric], "matched allocation")
        best = max(entries, key=lambda r: r["balanced_accuracy"])
        _match(best[metric], scored["hindsight"][metric], "hindsight")
        for key in ("gain", "flag", "confidence"):
            if key in plans:
                _match(indexed[plans[key]][metric], scored[key][metric], "ranked pipeline")
        raw_key = "ba" if metric == "balanced_accuracy" else "f1"
        for row in rows:
            _match(row[raw_key][row["default_action"]], scored["default"][metric], "common default")
    return single_scores(rows, plans)


def stats(records, screen):
    rows = records["rows"]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate holdout cases")
    selected = [r for r in rows if r["rank"]["gain"] <= r["batch_size"] // 4]
    vars_by_batch = defaultdict(set)
    for r in rows:
        vals = r["task"], r["request"]["tag"], flag(r["task"], r["profile"])
        vars_by_batch[r["source"], r["fold"], r["model"]].add(vals)
    costs = records["whole"]
    return {
        "n": len(rows),
        "inspections": len(selected),
        "calls": sum(r["cost"]["calls"] for r in costs),
        "tokens": sum(r["cost"]["input_tokens"] for r in costs),
        "computed_passes": records["computed_passes"],
        "allocations": sum(b["allocations"] for b in costs),
        "single": report_outcome(records["single"]),
        "whole": report_outcome(records["whole"]),
        "better": sum(difference(r) > 1e-11 for r in selected),
        "worse": sum(difference(r) < -1e-11 for r in selected),
        "same": sum(abs(difference(r)) <= 1e-11 for r in selected),
        "changed": sum(r["schema"]["action"] != r["summary"]["action"] for r in rows),
        "bounds": bound(rows),
        "flag_constant": sum(len(v) == 1 for v in vars_by_batch.values()),
        "flag_replaced": sum(r["rank"]["flag"] > r["batch_size"] // 4 for r in selected)
        if "flag" in selected[0]["rank"]
        else None,
        "audit": audit(rows),
        "calibration": {key: diagnostic(rows, key) for key in ("schema", "summary")},
        "selective": summarize_screen(rows, screen),
        "stop": flexible(rows),
    }


def as_csv(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def decisions(records):
    data = []
    for agent, experiment in records.items():
        for r in experiment["rows"]:
            k = r["batch_size"] // 4
            take = r["rank"]["gain"] <= k
            flag_rank = r["rank"].get("flag")
            a, b = r["schema"]["action"], r["summary"]["action"]
            data.append(
                {
                    "agent": agent,
                    "uci_id": r["source"],
                    "id": r["id"],
                    "column": r["column"],
                    "task": r["task"],
                    "model": r["model"],
                    "fold": r["fold"],
                    "tag": r["request"]["tag"],
                    "batch_size": r["batch_size"],
                    "rank": r["rank"]["gain"],
                    "predicted_pp": r["estimated_gain_pp"],
                    "inspected": int(take),
                    "flag_inspected": int(flag_rank <= k) if flag_rank else "",
                    "schema": a,
                    "summary": b,
                    "selected": b if take else a,
                    "schema_ba": r["ba"][a],
                    "summary_ba": r["ba"][b],
                    "default_ba": r["ba"][r["default_action"]],
                    "observed_gain_pp": 100 * difference(r),
                }
            )
    return as_csv(data)


def rebuild(root: Path, folder: Path):
    token, studies, flags = load_state(root)
    records = {k: {"single": [], "whole": [], "rows": [], "computed_passes": 0} for k in AGENTS}
    meta = []
    fits = {"single": 0, "whole": 0}
    for i, spec in registry().items():
        score, agents, inputs = sources(folder, spec, token)
        doc = read(folder / "batches" / f"{i}.json")
        if doc["inputs"] != inputs:
            raise ValueError("Different external pipeline input")
        info = score["info"]
        if sum(r["n_test"] for r in info["folds"]) != info["n"] or any(
            r["overlap"]
            or min(r["least_train"], r["least_test"]) <= 0
            or r["n_train"] + r["n_test"] != info["n"]
            for r in info["folds"]
        ):
            raise ValueError("Invalid held-out partitions")
        meta.append(info)
        fits["single"] += score["fits"]
        fits["whole"] += doc["fits"]
        pairs = prepare(spec, score, agents, studies, flags)
        if len(pairs) != 6 * len(AGENTS):
            raise ValueError("Incorrect source batch count")
        for name in AGENTS:
            records[name]["computed_passes"] += agents[name]["actual_passes"]
        for full in doc["results"]:
            name = full["agent"]
            key = full["fold"], full["model"], name
            if key not in pairs or full["source"] != i:
                raise ValueError("Unexpected or duplicate external batch")
            rows, plans = pairs.pop(key)
            simple = verify_batch(full, rows, plans)
            record = records[name]
            record["single"].append({"source": i, "group": full["group"], "policies": simple})
            record["whole"].append(full)
            record["rows"].extend(rows)
        if pairs:
            raise ValueError("External study is incomplete")
    output = {name: stats(exp, studies[name]["screen"]) for name, exp in records.items()}
    effects = []
    for name, v in output.items():
        if v["n"] != 426 or v["inspections"] != 84 or v["single"]["batches"] != 72:
            raise ValueError("UCI population differs from the locked plan")
        for view in ["single", "whole"]:
            outcome = v[view]
            for s in meta:
                group = f"uci-{s['id']}"
                effects.append(
                    {
                        "agent": name,
                        "endpoint": view,
                        "uci_id": s["id"],
                        "source": s["name"],
                        "effect_pp": outcome["groups"][group],
                        "vs_default_pp": outcome["vs_default"]["groups"][group],
                        "flag_vs_router_pp": outcome.get("flag_vs_gain", {})
                        .get("groups", {})
                        .get(group, ""),
                    }
                )
    summary = {
        "study": PILOT,
        "registry": REGISTRY,
        "metadata": METADATA,
        "sources": meta,
        "fits": fits,
        "rows": sum(d["n"] for d in meta),
        "studies": output,
        "budget": CAP,
    }
    return summary, {"actions.csv": decisions(records), "effects.csv": as_csv(effects)}


def verify(root, folder):
    summary, files = rebuild(root, folder)

    # JSON numbers are compared with a tight tolerance to allow cross-platform BLAS.
    def compare(got, expected):
        if isinstance(expected, dict) and got.keys() == expected.keys():
            for k, v in expected.items():
                compare(got[k], v)
        elif isinstance(expected, list) and len(got) == len(expected):
            for x, y in zip(got, expected, strict=True):
                compare(x, y)
        elif isinstance(expected, float):
            _match(got, expected, "saved summary")
        elif got != expected:
            raise ValueError("Incorrect external summary")

    compare(read(folder / "summary.json"), summary)
    for name, blob in files.items():
        if (folder / name).read_bytes() != blob:
            raise ValueError("Incorrect external CSV: " + name)
    return {
        "external_sources": len(summary["sources"]),
        "external_rows": summary["rows"],
        "external_batches": sum(s["whole"]["batches"] for s in summary["studies"].values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("results"))
    parser.add_argument("--folder", type=Path, default=Path("runs/external"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        print(verify(args.root, args.folder))
        return
    report, files = rebuild(args.root, args.folder)
    if any((args.folder / file).exists() for file in [*files, "summary.json"]):
        raise ValueError("Choose a new UCI report destination or use --check")
    save(args.folder / "summary.json", report)
    for name, blob in files.items():
        (args.folder / name).write_bytes(blob)
    for k, d in report["studies"].items():
        print(k, d["n"], "single", d["single"]["effect_pp"], "whole", d["whole"]["effect_pp"])


if __name__ == "__main__":
    main()
