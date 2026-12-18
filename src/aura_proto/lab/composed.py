"""Replay budgets on entire pipelines. Exhaustive matched sampling includes multiplicity."""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from collections.abc import Callable
from itertools import combinations
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from aura_proto.lab.agent import Choice
from aura_proto.lab.analysis import inspect_probability, interval
from aura_proto.lab.bundle import load_report
from aura_proto.lab.data import Table, catalog, digest, folds, read_table
from aura_proto.lab.evidence import MODELS, Request
from aura_proto.lab.experiment import case_id, read, save
from aura_proto.lab.policy import GainPolicy
from aura_proto.lab.portable import Portable
from aura_proto.lab.runtime import execute
from aura_proto.lab.scoring import Evaluator
from aura_proto.lab.selective import screen
from aura_proto.oracle.leakage import Fold

BUDGET = 0.25
METRICS = ("balanced_accuracy", "macro_f1")
Plan = tuple[str, ...]


class Recorded:
    """A deterministic fixed model, with no access to IDs, rankings or outcomes."""

    def __init__(self, rows: list[dict]):
        self.lookup = {}
        for item in rows:
            req = Request(**item["request"])
            for view, profile in [("schema", None), ("summary", item["profile"])]:
                key = (req, json.dumps(profile, sort_keys=True))
                choice = Choice(**item[view])
                if self.lookup.setdefault(key, choice) != choice:
                    raise ValueError("Conflicting decisions for identical requests")

    def ask(self, req: Request, profile: dict | None = None) -> Choice:
        try:
            return self.lookup[(req, json.dumps(profile, sort_keys=True))]
        except KeyError as err:
            raise ValueError("No matching recorded decision for this input") from err


def allocations(batch: list[dict], budget: float) -> Counter[Plan]:
    if not 0 <= budget <= 1 or not batch:
        raise ValueError("Invalid inspection capacity")
    n = len(batch)
    k = math.floor(n * budget)
    if math.comb(n, k) > 100000:
        raise ValueError("Too many allocations for exact evaluation")
    return Counter(
        tuple(r["summary" if i in take else "schema"]["action"] for i, r in enumerate(batch))
        for take in combinations(range(n), k)
    )


def score_plans(plans: Counter[Plan], score: Callable[[Plan], dict]):
    details = [
        {"actions": plan, "multiplicity": n, **score(plan)} for plan, n in sorted(plans.items())
    ]
    total = sum(plans.values())
    expectation = {m: math.fsum(d[m] * d["multiplicity"] for d in details) / total for m in METRICS}
    best = max(details, key=lambda d: d["balanced_accuracy"])
    return expectation, {m: best[m] for m in METRICS}, details


def combine(rows: list[dict]):
    if not rows:
        raise ValueError("No complete batches to compare")
    groups = defaultdict(lambda: defaultdict(list))
    for record in rows:
        groups[record["group"]][record["source"]].append(record["policies"])
    means = {}
    for name in rows[0]["policies"]:
        by_group = {}
        for label, sources in groups.items():
            values = [
                np.mean([[r[name][m] for m in METRICS] for r in source], axis=0)
                for source in sources.values()
            ]
            by_group[label] = dict(zip(METRICS, np.mean(values, axis=0).tolist(), strict=True))
        means[name] = {
            **{m: float(np.mean([v[m] for v in by_group.values()])) for m in METRICS},
            "by_group": by_group,
        }
    results = {}
    for baseline in ["random", "default"]:
        diffs = {
            g: 100
            * (
                means["gain"]["by_group"][g]["balanced_accuracy"]
                - means[baseline]["by_group"][g]["balanced_accuracy"]
            )
            for g in groups
        }
        effect = {
            "effect_pp": float(np.mean(list(diffs.values()))),
            "interval_pp": interval(list(diffs.values())),
            "groups": diffs,
        }
        if baseline == "random":
            results.update(effect)
        else:
            results["vs_default"] = effect
    return {**results, "batches": len(rows), "policies": means}


def _gate(batch: list[dict], table: Table, fold: Fold, model: str, study: dict, agent):
    seen = []

    def release(col):
        seen.append(col)
        return table.x[col].iloc[list(fold.train)]

    items = [(r["column"], r["task"]) for r in batch]
    handles = {col: case_id(table, fold, col, model) for col, _ in items}
    live = execute(items, model, BUDGET, GainPolicy(**study["policy"]), agent, release, handles)
    selected = [r["column"] for r in batch if inspect_probability(r, "gain", BUDGET)]
    if seen != selected or live["inspections"] != len(seen):
        raise ValueError("Permit release does not match the replay")
    expected_calls = expected_tokens = 0
    for row, made in zip(batch, live["decisions"], strict=True):
        take = made["column"] in selected
        view = "summary" if take else "schema"
        if (
            handles[made["column"]] != row["id"]
            or made["profile"] != (row["profile"] if take else None)
            or row["schema"]["action"] != made["before"]
            or row[view]["action"] != made["after"]
            or not math.isclose(row["estimated_gain_pp"], made["estimated_gain_pp"], abs_tol=1e-10)
        ):
            raise ValueError("Inputs or actions do not match the held-out replay")
        expected_calls += row["schema"]["calls"] + take * row["summary"]["calls"]
        expected_tokens += row["schema"]["tokens"] + take * row["summary"]["tokens"]
    if (live["calls"], live["input_tokens"]) != (expected_calls, expected_tokens):
        raise ValueError("Incorrect inspection cost")
    return live


def _batch(rows, table, fold, model, study, agent, evaluator):
    live = _gate(rows, table, fold, model, study, agent)
    columns = [r["column"] for r in rows]

    def score(plan):
        values = evaluator.pipeline(dict(zip(columns, plan, strict=True)), model)
        if values["n"] != len(fold.test):
            raise ValueError("Mismatched test population")
        return {m: values[m] for m in METRICS}

    def route(key):
        return tuple(
            r["summary" if inspect_probability(r, key, BUDGET) else "schema"]["action"]
            for r in rows
        )

    plans = allocations(rows, BUDGET)
    gain_plan = tuple(d["after"] for d in live["decisions"])
    if gain_plan not in plans or gain_plan != route("gain"):
        raise ValueError("Learned policy is outside the comparison set")
    screened = [
        screen(study["screen"], Request(**r["request"]), step["after"], step["inspected"])
        for r, step in zip(rows, live["decisions"], strict=True)
    ]
    policies = {
        "selective": score(tuple(v["action"] for v in screened)),
        "default": score(tuple(r["default_action"] for r in rows)),
        "profile_rule": score(tuple(r["profile_action"] for r in rows)),
        "gain": score(gain_plan),
        **{k: score(route(k)) for k in ("schema", "always", "confidence", "task", "no_confidence")},
    }
    policies["random"], policies["hindsight"], detail = score_plans(plans, score)
    return {
        "source": table.source.id,
        "group": table.source.group,
        "fold": fold.index,
        "model": model,
        "n_test": len(fold.test),
        "policies": policies,
        "columns": columns,
        "selected": [d["column"] for d in live["decisions"] if d["inspected"]],
        "cost": {k: live[k] for k in ("inspections", "calls", "input_tokens")},
        "gain_actions": gain_plan,
        "selective_actions": [v["action"] for v in screened],
        "allocations": sum(plans.values()),
        "plans": detail,
    }


def run(report_dir: Path, data: Path, out: Path) -> dict:
    report = load_report(report_dir)
    sha = hashlib.sha256((report_dir / "study.json").read_bytes()).hexdigest()
    names = (
        "composed.py",
        "runtime.py",
        "scoring.py",
        "data.py",
        "evidence.py",
        "analysis.py",
        "portable.py",
        "policy.py",
        "selective.py",
    )
    code = hashlib.sha256(
        b"".join(Path(__file__).with_name(n).read_bytes() for n in names)
    ).hexdigest()
    batches = defaultdict(list)
    agents = {}
    for name, scopes in report["studies"].items():
        for scope, study in scopes.items():
            agents[name, scope] = (
                Portable(study["weights"]) if name == "portable" else Recorded(study["rows"])
            )
            for row in study["rows"]:
                batches[row["source"], row["fold"], row["model"], name, scope].append(row)
    results = []
    fit_count = 0
    with threadpool_limits(limits=1):
        for source, spec in catalog().items():
            if spec.partition != "evaluation":
                continue
            path = out / "batches" / f"{source}.json"
            if path.exists():
                record = read(path)
                if (record["study"], record["code"], record["source"]) != (sha, code, source):
                    raise ValueError("Use an empty output directory for this study")
            else:
                table = read_table(spec, data)
                rows = []
                count = 0
                for fold in folds(table.x, table.y):
                    ref = report["sources"][str(source)]["folds"][fold.index]
                    if ref["test_digest"] != digest(str(fold.test)):
                        raise ValueError("The fold differs from the recorded evaluation split")
                    ev = Evaluator(table, fold)
                    for (name, scope), agent in agents.items():
                        study = report["studies"][name][scope]
                        for model in MODELS:
                            batch = batches[source, fold.index, model, name, scope]
                            if not batch:
                                continue
                            result = _batch(batch, table, fold, model, study, agent, ev)
                            rows.append({"agent": name, "scope": scope, **result})
                    count += ev.fits
                record = {
                    "study": sha,
                    "source": source,
                    "code": code,
                    "fits": count,
                    "results": rows,
                }
                save(path, record)
            results.extend(record["results"])
            fit_count += record["fits"]
            print(f"{source} {spec.name} • {record['fits']} distinct fits", flush=True)
    summary = {}
    for name, scope in agents:
        group = [r for r in results if r["agent"] == name and r["scope"] == scope]
        stats = combine(group)
        n = sum(len(r["columns"]) for r in group)
        if n != len(report["studies"][name][scope]["rows"]):
            raise ValueError("Lost observations")
        stats.update(
            cases=n,
            inspections=sum(r["cost"]["inspections"] for r in group),
            allocations=sum(r["allocations"] for r in group),
            by_model={m: combine([r for r in group if r["model"] == m]) for m in MODELS},
        )
        summary.setdefault(name, {})[scope] = stats
        print(
            name,
            scope,
            "vs random",
            stats["effect_pp"],
            "vs default",
            stats["vs_default"]["effect_pp"],
        )
    output = {"study": sha, "code": code, "fits": fit_count, "budget": BUDGET, "studies": summary}
    save(out / "summary.json", output)
    return output
