"""Rebuild exploratory supervised and exchangeable references from stored runs."""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from aura_proto.lab.analysis import interval
from aura_proto.lab.bundle import load_report
from aura_proto.lab.evidence import MODELS
from aura_proto.lab.experiment import read, save
from aura_proto.lab.external_collect import AGENTS
from aura_proto.lab.external_compose import load_state, prepare, sources
from aura_proto.lab.external_data import registry
from aura_proto.lab.inner_run import METRICS, SETS, cases, check, identity, match, sha
from aura_proto.lab.symmetry import batch


def groups(records: list[dict], key: str):
    """Equal fields per batch, batches per dataset, datasets per group and groups."""
    by = defaultdict(lambda: defaultdict(list))
    for r in records:
        by[r["group"]][r["source"]].append(r[key])
    return {g: fmean(fmean(parts) for parts in sources.values()) for g, sources in by.items()}


def paired(records, a, b):
    left, right = groups(records, a), groups(records, b)
    changes = {g: 100 * (v - right[g]) for g, v in left.items()}
    values = list(changes.values())
    return {
        "groups": changes,
        "effect_pp": fmean(values),
        "interval_pp": interval(values),
        "better": sum(x > 1e-9 for x in values),
        "worse": sum(x < -1e-9 for x in values),
    }


def aggregate(rows, view):
    prefix = view + "_"
    summary = {}
    for name in ("supervised", "default", "gain"):
        summary[name] = {
            metric: fmean(groups(rows, prefix + name + "_" + metric).values()) for metric in METRICS
        }
    for name in ("default", "gain"):
        summary["vs_" + name] = paired(
            rows, prefix + "supervised_balanced_accuracy", prefix + name + "_balanced_accuracy"
        )
    return summary


def summarize(rows, agents, expected):
    report = {
        "datasets": len({d["source"] for d in rows}),
        "groups": len({d["group"] for d in rows}),
        "batches": len(rows),
        "fields": sum(d["fields"] for d in rows),
        "changes": sum(d["changes"] for d in rows),
        "outer_fits": sum(d["outer_fits"] for d in rows),
        "inner_fits": sum(d["inner_fits"] for d in rows),
        "by_model": {},
        "symmetry": {},
    }
    if tuple(report[x] for x in ["datasets", "groups", "batches", "fields"]) != expected:
        raise ValueError("Unexpected reference study population")
    for mode in ["single", "whole"]:
        report[mode] = aggregate(rows, mode)
        for name in MODELS:
            report["by_model"].setdefault(name, {})[mode] = aggregate(
                [r for r in rows if r["model"] == name], mode
            )
    for name in AGENTS:
        values = agents[name]
        if len(values) != len(rows):
            raise ValueError("Missing symmetry comparisons")
        names = ["fixed", "equal_cutoff", "context_best", "best"]
        if name != "portable":
            names.append("flag_best")
        report["symmetry"][name] = {
            "identical": sum(d["classes"] == 1 for d in values),
            "subsets": sum(d["allocations"] for d in values),
            "vectors": sum(d["count_vectors"] for d in values),
            "tie_batches": sum(d["tie_allocations"] > 1 for d in values),
            "uniform": fmean(groups(values, "uniform").values()),
            **{k: paired(values, k, "uniform") for k in names},
        }
    return report


def add_scores(trial, rows, full):
    ordered = {r["column"]: r for r in rows}
    if len(ordered) != len(rows) or {x["column"] for x in trial["choices"]} != set(ordered):
        raise ValueError("Different fields for search and router")
    result = {
        "source": full["source"],
        "group": full["group"],
        "model": full["model"],
        "fields": len(rows),
        "changes": sum(x["action"] != x["default"] for x in trial["choices"]),
        "inner_fits": trial["inner_fits"],
        "outer_fits": trial["outer_fits"],
    }
    for x in trial["choices"]:
        row = ordered[x["column"]]
        if x["id"] != row["id"] or x["task"] != row["task"]:
            raise ValueError("Incorrect decision alignment")
    for m, short in zip(METRICS, ["ba", "f1"], strict=True):
        single = []
        for r in rows:
            action = r["summary" if r["rank"]["gain"] <= len(rows) // 4 else "schema"]["action"]
            single.append(r[short][action])
        match(full["policies"]["default"][m], trial["default"][m])
        result.update(
            {
                "single_supervised_" + m: fmean(x[m] for x in trial["scores"].values()),
                "whole_supervised_" + m: trial["pipeline"][m],
                "single_default_" + m: trial["default"][m],
                "whole_default_" + m: trial["default"][m],
                "single_gain_" + m: fmean(single),
                "whole_gain_" + m: full["policies"]["gain"][m],
            }
        )
    return result


def build(root: Path, folder: Path):
    token, studies, flags = load_state(root)
    external = root / "external"
    raw = read(external / "summary.json")["studies"]
    pilot = load_report(root / "pilot")["studies"]
    composed = read(root / "composed" / "summary.json")["studies"]
    all_rows = {c: [] for c in SETS}
    measures = {c: defaultdict(list) for c in SETS}
    for collection, i, scores in cases(root):
        trial = read(folder / collection / f"{i}.json")
        check(trial, read(scores), identity(collection, i, scores))
        current = {(d["fold"], d["model"]): d for d in trial["batches"]}
        if collection == "openml":
            saved = read(root / "composed" / "batches" / f"{i}.json")["results"]
            saved = [d for d in saved if d["scope"] == "primary"]
            cases_by_batch = defaultdict(list)
            for name in AGENTS:
                for r in studies[name]["rows"]:
                    if r["source"] == i:
                        cases_by_batch[r["fold"], r["model"], name].append(r)
        else:
            spec = registry()[i]
            score, votes, inputs = sources(external, spec, token)
            saved_record = read(external / "batches" / f"{i}.json")
            if saved_record["inputs"] != inputs:
                raise ValueError("Mismatched external inputs")
            saved = saved_record["results"]
            cases_by_batch = {
                k: v[0] for k, v in prepare(spec, score, votes, studies, flags).items()
            }
        if len(cases_by_batch) != len(AGENTS) * 6:
            raise ValueError("Missing study batch")
        for d in saved:
            name = d["agent"]
            if d["group"] != trial["group"] or d["source"] != i:
                raise ValueError("Misaligned study source")
            rows = cases_by_batch.pop((d["fold"], d["model"], name))
            result = batch(rows, d)
            measures[collection][name].append({"source": i, "group": d["group"], **result})
            if name == "large":
                baseline = current.pop((d["fold"], d["model"]))
                all_rows[collection].append(add_scores(baseline, rows, d))
        if cases_by_batch or current:
            raise ValueError("Missing study results")
    reports = {}
    for key, expected in zip(SETS, [(9, 8, 54, 384), (12, 12, 72, 426)], strict=True):
        report = summarize(all_rows[key], measures[key], expected)
        for name in AGENTS:
            base = composed[name]["primary"] if key == "openml" else raw[name]["whole"]
            match(report["symmetry"][name]["fixed"]["effect_pp"], base["effect_pp"])
            match(
                report["symmetry"][name]["uniform"], base["policies"]["random"]["balanced_accuracy"]
            )
        for view in ["single", "whole"]:
            benchmark = (
                raw["large"][view]
                if key == "uci"
                else (
                    pilot["large"]["primary"]["primary"]
                    if view == "single"
                    else composed["large"]["primary"]
                )
            )
            for k in ["gain", "default"]:
                for m in METRICS:
                    match(report[view][k][m], benchmark["policies"][k][m])
        reports[key] = report
    return {
        "study": sha(root / "pilot" / "study.json"),
        "external": sha(external / "summary.json"),
        "composed": sha(root / "composed" / "summary.json"),
        "collections": reports,
    }


def verify(root, folder):
    expected = build(root, folder)

    def compare(a, b):
        if isinstance(b, dict):
            if not isinstance(a, dict) or set(a) != set(b):
                raise ValueError("Different fields in reference report")
            for k in b:
                compare(a[k], b[k])
        elif isinstance(b, list):
            for x, y in zip(a, b, strict=True):
                compare(x, y)
        elif isinstance(b, float):
            match(a, b)
        elif a != b:
            raise ValueError("Incorrect reference report")

    compare(read(folder / "summary.json"), expected)
    return {
        "supervised_inner_fits": sum(s["inner_fits"] for s in expected["collections"].values()),
        "symmetry_batches": sum(s["batches"] for s in expected["collections"].values())
        * len(AGENTS),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("results"))
    p.add_argument("--folder", type=Path, default=Path("runs/supervised"))
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.check:
        print(verify(args.root, args.folder))
        return
    path = args.folder / "summary.json"
    if path.exists():
        raise SystemExit("Use a new output folder or --check")
    result = build(args.root, args.folder)
    save(path, result)
    for k, r in result["collections"].items():
        print(
            k,
            r["inner_fits"],
            r["changes"],
            "changed",
            r["whole"]["vs_default"]["effect_pp"],
            "pp vs defaults",
        )


if __name__ == "__main__":
    main()
