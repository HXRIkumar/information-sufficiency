"""External holdout. Rank without scores and compare paired actions and whole recipes."""

from __future__ import annotations

import math
from statistics import fmean

import numpy as np

from aura_proto.lab.agent import Choice
from aura_proto.lab.analysis import context, difference, interval, profile_rule
from aura_proto.lab.composed import METRICS, _gate, allocations, combine, score_plans
from aura_proto.lab.evidence import Request
from aura_proto.lab.metadata import with_flag
from aura_proto.lab.policy import GainPolicy, priority_order
from aura_proto.lab.selective import screen

CAP = 0.25


def assign(rows: list[dict], policy: GainPolicy, augmented: GainPolicy | None):
    """Both learned rankers run before summary choices or outcomes are joined."""
    if (
        not rows
        or {r["partition"] for r in rows} != {"external"}
        or len({(r["source"], r["fold"], r["model"], r["group"]) for r in rows}) != 1
        or len({r["id"] for r in rows}) != len(rows)
    ):
        raise ValueError("Use a single external batch with distinct cases")
    if any(p and rows[0]["group"] in p.training_groups for p in (policy, augmented)):
        raise ValueError("Source group already seen in development")
    initial = [context(r) for r in rows]
    values = {"gain": policy.predict(initial), "confidence": [-c.prior.confidence for c in initial]}
    if augmented:
        values["flag"] = augmented.predict([with_flag(r, True) for r in rows])
    for pos, r in enumerate(rows):
        r.update(batch_size=len(rows), estimated_gain_pp=values["gain"][pos], rank={})
    for key, scores in values.items():
        if not all(map(math.isfinite, scores)):
            raise ValueError("Nonfinite priority")
        for rank, i in enumerate(priority_order(initial, scores), start=1):
            rows[i]["rank"][key] = rank


def recipes(rows, fallback):
    """Build deployable action plans first. Hindsight is evaluated separately."""
    k = len(rows) // 4
    plans = {
        key: []
        for key in ("schema", "always", "default", "profile_rule", "selective", *rows[0]["rank"])
    }
    for r in rows:
        req = Request(**r["request"])
        first, second = r["schema"]["action"], r["summary"]["action"]
        if first not in req.actions or second not in req.actions:
            raise ValueError("Invalid model choice")
        r["default_action"] = req.actions[0]
        r["profile_action"] = profile_rule(req, r["profile"])
        plans["schema"].append(first)
        plans["always"].append(second)
        plans["default"].append(req.actions[0])
        plans["profile_rule"].append(r["profile_action"])
        for name, rank in r["rank"].items():
            plans[name].append(second if rank <= k else first)
        selected = r["rank"]["gain"] <= k
        verdict = screen(fallback, req, plans["gain"][-1], selected)
        plans["selective"].append(verdict["action"])
    return {name: tuple(actions) for name, actions in plans.items()}


def single_scores(rows, plans):
    k = len(rows) // 4
    order = priority_order([context(r) for r in rows], [difference(r) for r in rows])
    oracle = tuple(
        r["summary" if i in order[:k] else "schema"]["action"] for i, r in enumerate(rows)
    )

    def score(plan, key):
        return fmean(r[key][a] for r, a in zip(rows, plan, strict=True))

    values = {}
    for name, plan in {**plans, "hindsight": oracle}.items():
        values[name] = {"balanced_accuracy": score(plan, "ba"), "macro_f1": score(plan, "f1")}
    values["random"] = {
        m: values["schema"][m] + k / len(rows) * (values["always"][m] - values["schema"][m])
        for m in METRICS
    }
    return values


def _choice(view, req, agent):
    choice = Choice(**view)
    p = choice.probabilities
    if (
        choice.action not in req.actions
        or len(p) != 3
        or not all(0 <= x <= 1 for x in p)
        or not math.isclose(math.fsum(p), 1.0, abs_tol=1e-6)
        or not 0 <= choice.agreement <= 1
        or choice.calls != (0 if agent == "portable" else 3)
        or (choice.tokens != 0 if agent == "portable" else choice.tokens <= 0)
        or (agent != "portable" and req.actions[int(np.argmax(np.round(p, 12)))] != choice.action)
    ):
        raise ValueError("Invalid held-out model decision")


def materialize(spec, name, part, model, study, extra, paired, scores, n_test):
    """Rebuild frozen ranks using only approved context. Join held-out scores afterwards."""
    rows = []
    task_names = spec["encoding"] + spec["imputation"]
    i = spec["id"]
    for index, col in enumerate(task_names):
        task = "encoding" if col in spec["encoding"] else "imputation"
        handle = f"{i}.{part}.{index}.{model}"
        item = paired[handle]
        req = Request.from_header(col, task, model)
        if item["column"] != col or item["fold"] != part or item["request"] != req.payload():
            raise ValueError("Model choices and the external registration disagree")
        _choice(item["schema"], req, name)
        rows.append(
            {
                "id": handle,
                "source": i,
                "group": f"uci-{i}",
                "partition": "external",
                "model": model,
                "task": task,
                "column": col,
                "fold": part,
                "request": req.payload(),
                "profile": item["profile"],
                "schema": item["schema"],
            }
        )
    assign(rows, GainPolicy(**study["policy"]), GainPolicy(**extra) if extra else None)
    for r in rows:
        req = Request(**r["request"])
        r["summary"] = paired[r["id"]]["summary"]
        _choice(r["summary"], req, name)
    plans = recipes(rows, study["screen"])
    for r in rows:
        outcomes = scores[r["id"]]
        if set(outcomes) != set(Request(**r["request"]).actions) or any(
            v["n"] != n_test or not all(0 <= v[m] <= 1 for m in METRICS) for v in outcomes.values()
        ):
            raise ValueError("Unmatched external classifier evaluation")
        r["ba"] = {a: v["balanced_accuracy"] for a, v in outcomes.items()}
        r["f1"] = {a: v["macro_f1"] for a, v in outcomes.items()}
    return rows, plans


def whole(rows, plans, table, part, study, agent, evaluator):
    """Validate the live gate before evaluating every allocation of this capacity."""
    model = rows[0]["model"]
    replay = _gate(rows, table, part, model, study, agent)
    columns = [r["column"] for r in rows]
    if tuple(d["after"] for d in replay["decisions"]) != plans["gain"]:
        raise ValueError("Frozen ranking and prospective decisions disagree")

    def score(plan):
        result = evaluator.pipeline(dict(zip(columns, plan, strict=True)), model)
        if result["n"] != len(part.test):
            raise ValueError("Whole-pipeline evaluation dropped rows")
        return {key: result[key] for key in METRICS}

    choices = allocations(rows, CAP)
    if any(
        plan not in choices for key, plan in plans.items() if key in {"gain", "confidence", "flag"}
    ):
        raise ValueError("A ranked strategy was outside its exact comparison set")
    policies = {key: score(plan) for key, plan in plans.items()}
    policies["random"], policies["hindsight"], details = score_plans(choices, score)
    return {
        "group": rows[0]["group"],
        "source": rows[0]["source"],
        "fold": part.index,
        "model": model,
        "selected": [r["id"] for r in rows if r["rank"]["gain"] <= len(rows) // 4],
        "columns": columns,
        "plans": details,
        "allocations": sum(choices.values()),
        "actions": plans,
        "policies": policies,
        "cost": {key: replay[key] for key in ("inspections", "calls", "input_tokens")},
    }


def leave_one(groups: dict[str, float]):
    if len(groups) < 2:
        raise ValueError("More than one source needed")
    effects = [fmean(v for g, v in groups.items() if g != omit) for omit in groups]
    return [min(effects), max(effects)]


def contrast(policies, first, second):
    a, b = policies[first]["by_group"], policies[second]["by_group"]
    values = {g: 100 * (a[g]["balanced_accuracy"] - b[g]["balanced_accuracy"]) for g in a}
    return {
        "effect_pp": fmean(values.values()),
        "groups": values,
        "interval_pp": interval(list(values.values())),
        "leave_one_pp": leave_one(values),
    }


def report_outcome(batches):
    report = combine(batches)
    report["leave_one_pp"] = leave_one(report["groups"])
    report["vs_default"]["leave_one_pp"] = leave_one(report["vs_default"]["groups"])
    if "flag" in report["policies"]:
        for key in ("gain", "random"):
            report["flag_vs_" + key] = contrast(report["policies"], "flag", key)
    return report
