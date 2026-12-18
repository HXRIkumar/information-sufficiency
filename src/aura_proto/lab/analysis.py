"""Join independent records, learn on development sources and replay held-out batches."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from aura_proto.lab.agent import Choice, render
from aura_proto.lab.data import DEFAULT_SEED, catalog
from aura_proto.lab.evidence import Request
from aura_proto.lab.experiment import PROTOCOL, read
from aura_proto.lab.families import family_signature, registry
from aura_proto.lab.policy import Context, Example, GainPolicy, priority_order

BUDGETS = (0, 0.10, 0.25, 0.50, 1)
VARIANTS = ("gain", "task", "no_confidence")
METHODS = (
    "default",
    "profile_rule",
    "schema",
    "always",
    "random",
    "confidence",
    *VARIANTS,
    "hindsight",
)


def join(root: Path, key: str, ids: list[int] | None = None) -> list[dict]:
    rows = []
    sources = catalog()
    if ids is not None and len(set(ids)) != len(ids):
        raise ValueError("Dataset IDs must be unique")
    for i in list(sources) if ids is None else ids:
        score, agent = (read(root / m / f"{i}.json") for m in ("scores", key))
        for m, r in [("scores", score), (key, agent)]:
            if (
                r["kind"] != m
                or r["source"] != json.loads(json.dumps(asdict(sources[i])))
                or r["protocol"] != PROTOCOL
                or r["seed"] != DEFAULT_SEED
                or r["code"] != family_signature(m)
            ):
                raise ValueError(f"Source or protocol mismatch at {m}/{i}")
        if agent["inference"]["revision"] != registry()[key]["revision"]:
            raise ValueError("Model revision mismatch")
        if (
            agent["n_rows"] != score["n_rows"]
            or agent["original_rows"] != score["original_rows"]
            or any(
                len(item["folds"]) != 3
                or sum(f["n_test"] for f in item["folds"]) != item["n_rows"]
                or any(f["n_train"] + f["n_test"] != item["n_rows"] for f in item["folds"])
                for item in (score, agent)
            )
        ):
            raise ValueError("Source population mismatch")
        if set(agent["cases"]) != set(score["cases"]) or not agent["cases"]:
            raise ValueError("Mismatched decision IDs")

        def units(record):
            return {f["fold"]: (f["test_digest"], f["n_test"]) for f in record["folds"]}

        if units(score) != units(agent) or set(units(agent)) != {0, 1, 2}:
            raise ValueError("Unmatched held-out populations")
        for handle, c in agent["cases"].items():
            outcome = score["cases"][handle]
            req = Request(**c["request"])
            render(req, c["profile"], 0)
            parts = handle.split(".")
            if (
                req != Request.from_header(c["column"], req.task, req.model)
                or len(parts) != 4
                or parts[:2] != [str(i), str(c["fold"])]
                or parts[-1] != req.model
            ):
                raise ValueError("Case metadata mismatch")
            for view in ("schema", "summary"):
                choice = Choice(**c[view])
                probs = choice.probabilities
                if (
                    choice.calls != 3
                    or choice.tokens <= 0
                    or len(probs) != 3
                    or not all(0 <= x <= 1 for x in probs)
                    or not math.isclose(sum(probs), 1, abs_tol=1e-6)
                    or not 0 <= choice.agreement <= 1
                    or req.actions[int(np.argmax(np.round(probs, 12)))] != choice.action
                ):
                    raise ValueError("Invalid choice distribution, action or cost")
            if set(outcome) != set(req.actions) or any(
                v["n"] != units(agent)[c["fold"]][1] for v in outcome.values()
            ):
                raise ValueError("Incomplete candidate population")
            if any(c[k]["action"] not in req.actions for k in ("schema", "summary")):
                raise ValueError("Unrecognized decision")
            for scores in outcome.values():
                if not all(0 <= scores[m] <= 1 for m in ("balanced_accuracy", "macro_f1")):
                    raise ValueError("Invalid score")
            rows.append(
                dict(
                    id=handle,
                    source=i,
                    group=sources[i].group,
                    partition=sources[i].partition,
                    model=req.model,
                    task=req.task,
                    **c,
                    ba={a: v["balanced_accuracy"] for a, v in outcome.items()},
                    f1={a: v["macro_f1"] for a, v in outcome.items()},
                )
            )
    return rows


def context(row: dict) -> Context:
    return Context(row["id"], Request(**row["request"]), Choice(**row["schema"]))


def difference(row: dict, metric: str = "ba") -> float:
    return row[metric][row["summary"]["action"]] - row[metric][row["schema"]["action"]]


def profile_rule(req: Request, p: dict) -> str:
    """Fixed data-only comparator. Sees a summary for every case but calls no LLM."""
    if req.task == "encoding":
        if p.get("distinct_band") in {"33-128", "129+"} and req.model == "hgb":
            return "frequency"
        return "one_hot"
    if req.task == "imputation":
        return "indicator" if p.get("missing_pct", 0) >= 5 else "median"
    if req.model == "lr" and p.get("outlier_pct", 0) >= 5:
        return "signed_log"
    return "standard"


def evaluate(records: list[dict], scope: str = "primary") -> dict:
    if scope not in ("primary", "extended"):
        raise ValueError("Unknown scope")
    rows = [r for r in records if scope == "extended" or r["task"] != "transform"]
    train = [
        Example(context(r), r["group"], "development", 100 * difference(r))
        for r in rows
        if r["partition"] == "development"
    ]
    policies = {kind: GainPolicy.fit(train, kind) for kind in VARIANTS}
    tested = [dict(r) for r in rows if r["partition"] == "evaluation"]
    if not tested or len({r["id"] for r in tested}) != len(tested):
        raise ValueError("Missing or duplicated evaluation cases")
    if {r["group"] for r in tested} & set(policies["gain"].training_groups):
        raise ValueError("A source group crosses the evaluation split")
    batches = defaultdict(list)
    for r in tested:
        batches[(r["source"], r["model"], r["fold"])].append(r)
    for batch in batches.values():
        inputs = [context(r) for r in batch]
        signals = {name: model.predict(inputs) for name, model in policies.items()}
        signals["confidence"] = [-item.prior.confidence for item in inputs]
        for pos, r in enumerate(batch):
            r["estimated_gain_pp"] = signals["gain"][pos]
            r["batch_size"] = len(batch)
            r["rank"] = {}
            r["profile_action"] = profile_rule(inputs[pos].request, r["profile"])
            r["default_action"] = inputs[pos].request.actions[0]

        for name, values in signals.items():
            for rank, j in enumerate(priority_order(inputs, values), start=1):
                batch[j]["rank"][name] = rank
        # Only this explicitly labeled benchmark is allowed to see evaluation gains.
        for rank, j in enumerate(priority_order(inputs, [difference(r) for r in batch]), start=1):
            batch[j]["hindsight_rank"] = rank
    return {
        "scope": scope,
        "policy": asdict(policies["gain"]),
        "train_n": len(train),
        "rows": tested,
    }


def inspect_probability(row: dict, name: str, budget: float) -> float:
    k = math.floor(row["batch_size"] * budget)
    if name == "random":
        return k / row["batch_size"]
    if name in ("default", "schema"):
        return 0.0
    if name in ("always", "profile_rule"):
        return 1.0
    rank = row["hindsight_rank"] if name == "hindsight" else row["rank"][name]
    return float(rank <= k)


def _utility(row: dict, name: str, p: float, metric: str) -> float:
    if name in ("default", "profile_rule"):
        return row[metric][row["default_action" if name == "default" else "profile_action"]]
    return row[metric][row["schema"]["action"]] + p * difference(row, metric)


def interval(values: list[float]) -> list[float]:
    if len(values) < 2:
        return []
    draws = np.random.default_rng(DEFAULT_SEED).choice(values, size=(10000, len(values)))
    return np.quantile(draws.mean(axis=1), [0.025, 0.975]).tolist()


def compare(rows: list[dict], budget: float) -> dict:
    if not rows or not 0 <= budget <= 1:
        raise ValueError("Invalid replay")
    # Average cases within a source, then datasets within a family, then families.
    grouped = defaultdict(lambda: defaultdict(list))
    for r in rows:
        grouped[r["group"]][r["source"]].append(r)
    results = {}
    for name in METHODS:
        by_group = {}
        inspected = calls = tokens = 0.0
        for g, datasets in grouped.items():
            scores = []
            for dataset in datasets.values():
                observed = []
                for row in dataset:
                    p = inspect_probability(row, name, budget)
                    observed.append([_utility(row, name, p, m) for m in ("ba", "f1")])
                    inspected += p
                    if name not in ("default", "profile_rule"):
                        calls += row["schema"]["calls"] + p * row["summary"]["calls"]
                        tokens += row["schema"]["tokens"] + p * row["summary"]["tokens"]
                scores.append(np.mean(observed, axis=0))
            by_group[g] = np.mean(scores, axis=0).tolist()
        result = np.mean(list(by_group.values()), axis=0)
        results[name] = {
            "balanced_accuracy": float(result[0]),
            "macro_f1": float(result[1]),
            "inspections": round(inspected, 8),
            "calls": round(calls, 8),
            "tokens": round(tokens, 8),
            "by_group": by_group,
        }
    diff = {
        g: 100 * (results["gain"]["by_group"][g][0] - results["random"]["by_group"][g][0])
        for g in grouped
    }
    return {
        "budget": budget,
        "n": len(rows),
        "policies": results,
        "groups": diff,
        "effect_pp": float(np.mean(list(diff.values()))),
        "interval_pp": interval(list(diff.values())),
    }


def diagnostic(rows: list[dict], view: str, tolerance: float = 0.005) -> dict:
    # Descriptive, case-weighted calibration against a fixed empirical score band.
    actual = np.array(
        [int(max(r["ba"].values()) - r["ba"][r[view]["action"]] <= tolerance + 1e-12) for r in rows]
    )
    conf = np.array([max(r[view]["probabilities"]) for r in rows])
    bins = np.minimum(9, (10 * conf).astype(int))
    points = []
    for i in sorted(np.unique(bins)):
        sel = bins == i
        points.append(
            {
                "bin": int(i),
                "n": int(sel.sum()),
                "frequency": float(actual[sel].mean()),
                "confidence": float(conf[sel].mean()),
            }
        )
    auc = float(roc_auc_score(1 - actual, 1 - conf)) if len(set(actual)) > 1 else None
    return {
        "n": len(rows),
        "tolerance": tolerance,
        "accuracy": float(actual.mean()),
        "brier": float(np.mean((conf - actual) ** 2)),
        "failure_auc": auc,
        "ece": sum(abs(b["confidence"] - b["frequency"]) * b["n"] for b in points) / len(rows),
        "bins": points,
    }


def summarize(study: dict) -> dict:
    rows = study["rows"]
    gains = [difference(r) * 100 for r in rows]
    primary = compare(rows, 0.25)
    return {
        "primary": primary,
        "curve": [compare(rows, b) for b in BUDGETS],
        "by_model": {m: compare([r for r in rows if r["model"] == m], 0.25) for m in ("lr", "hgb")},
        "calibration": {v: diagnostic(rows, v) for v in ("schema", "summary")},
        "helped": sum(x > 1e-9 for x in gains),
        "hurt": sum(x < -1e-9 for x in gains),
        "tied": sum(abs(x) <= 1e-9 for x in gains),
        "changed": sum(r["schema"]["action"] != r["summary"]["action"] for r in rows),
    }
