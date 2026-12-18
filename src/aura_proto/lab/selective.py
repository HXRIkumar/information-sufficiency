"""Exploratory measurements. All policy fitting is isolated from evaluation scores."""

from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from aura_proto.lab.analysis import context, difference, inspect_probability, interval
from aura_proto.lab.evidence import Request
from aura_proto.lab.policy import GainPolicy, select

BUDGET = 0.25


def _batches(rows):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["source"], r["fold"], r["model"]].append(r)
    return list(grouped.values())


def _effect(rows, values):
    families = defaultdict(lambda: defaultdict(list))
    for r, value in zip(rows, values, strict=True):
        families[r["group"]][r["source"]].append(value)
    means = {
        g: float(np.mean([np.mean(items) for items in sources.values()]))
        for g, sources in families.items()
    }
    return {
        "groups": means,
        "effect_pp": float(np.mean(list(means.values()))),
        "interval_pp": interval(list(means.values())),
    }


def bound(rows):
    """Finite-batch references on observed outcomes. Never use either at test time."""
    batches = _batches(rows)
    identical = 0
    outputs = {}
    for batch in batches:
        n = len(batch)
        k = math.floor(n * BUDGET)
        groups = defaultdict(list)
        for r in batch:
            groups[Request(**r["request"])].append(100 * difference(r))
        identical += int(len(groups) == 1)
        raw = [gain for values in groups.values() for gain in values]
        pooled = [float(np.mean(values)) for values in groups.values() for _ in values]
        random = math.fsum(raw) * k / n
        best = (math.fsum(sorted(raw, reverse=True)[:k]) - random) / n
        restricted = (math.fsum(sorted(pooled, reverse=True)[:k]) - random) / n
        if best < restricted - 1e-10 or restricted < -1e-10:
            raise ValueError("Inconsistent information references")
        for r in batch:
            outputs[r["id"]] = (max(0.0, restricted), max(0.0, best))
    aggregate = []
    for i in range(2):
        aggregate.append(_effect(rows, [outputs[r["id"]][i] for r in rows]))
    return {
        "context_pp": aggregate[0]["effect_pp"],
        "individual_pp": aggregate[1]["effect_pp"],
        "indistinguishable_batches": identical,
        "batches": len(batches),
        "context": aggregate[0],
        "individual": aggregate[1],
    }


def minimum_mean(values):
    if len(values) < 2 or not all(map(math.isfinite, values)):
        raise ValueError("At least two finite group gains required")
    return (math.fsum(values) - max(values)) / (len(values) - 1)


def _key(req, action, inspected):
    return "/".join([req.task, req.model, "summary" if inspected else "schema", action])


def fit_screen(train):
    if not train or any(r["partition"] != "development" for r in train):
        raise ValueError("Only development sources may train the screen")
    observed = defaultdict(lambda: defaultdict(list))
    for r in train:
        req = Request(**r["request"])
        first = req.actions[0]
        for view in ("schema", "summary"):
            action = r[view]["action"]
            if action == first:
                continue
            if action not in req.actions:
                raise ValueError("Invalid candidate")
            observed[_key(req, action, view == "summary")][r["group"]].append(
                100 * (r["ba"][action] - r["ba"][first])
            )
    table = {}
    for key, groups in observed.items():
        means = {g: float(np.mean(items)) for g, items in sorted(groups.items())}
        worst = minimum_mean(list(means.values())) if len(means) >= 2 else None
        table[key] = {
            "by_group_pp": means,
            "groups": len(means),
            "min_mean_pp": worst,
            "supported": bool(len(means) >= 3 and worst > 1e-10),
        }
    return table


def screen(table: dict, req: Request, action: str, inspected: bool):
    if action not in req.actions:
        raise ValueError("Proposal does not match requested task")
    default = req.actions[0]
    item = table.get(_key(req, action, inspected), {})
    groups = item.get("groups", 0)
    decline = action != default and not item.get("supported", False)
    if action == default:
        reason = "Matches default"
    elif not decline:
        reason = "Supported across development groups"
    elif groups < 3:
        reason = "Fewer than three supporting source groups"
    else:
        reason = "Unstable advantage over default"
    return {
        "action": default if decline else action,
        "abstain": decline,
        "reason": reason,
        "groups": groups,
        "min_mean_pp": item.get("min_mean_pp"),
    }


def summarize_screen(rows, table):
    accepted = []
    values = []
    f1 = []
    vs_default = []
    vs_router = []
    inspected = proposed = 0
    for r in rows:
        take = bool(inspect_probability(r, "gain", BUDGET))
        req = Request(**r["request"])
        chosen = r["summary" if take else "schema"]["action"]
        verdict = screen(table, req, chosen, take)
        score = r["ba"][verdict["action"]]
        values.append(score)
        f1.append(r["f1"][verdict["action"]])
        vs_default.append(100 * (score - r["ba"][req.actions[0]]))
        vs_router.append(100 * (score - r["ba"][chosen]))
        inspected += take
        proposed += chosen != req.actions[0]
        if not verdict["abstain"]:
            accepted.append(max(r["ba"].values()) - score <= 0.005 + 1e-12)
    return {
        "n": len(rows),
        "inspections": inspected,
        "abstentions": len(rows) - len(accepted),
        "coverage": len(accepted) / len(rows),
        "nondefault_proposals": proposed,
        "accepted_within_half_pp": float(np.mean(accepted)) if accepted else None,
        "balanced_accuracy": _effect(rows, values)["effect_pp"],
        "macro_f1": _effect(rows, f1)["effect_pp"],
        "vs_default": _effect(rows, vs_default),
        "vs_router": _effect(rows, vs_router),
    }


def transfer(study, policy):
    target = study["rows"]
    router = GainPolicy(**policy)
    if set(router.training_groups) & {r["group"] for r in target}:
        raise ValueError("Cannot transfer to a development group")
    selected = set()
    for batch in _batches(target):
        initial = [context(r) for r in batch]
        selected.update(select(initial, router.predict(initial), BUDGET))
    delta = [
        100 * (int(r["id"] in selected) - inspect_probability(r, "random", BUDGET)) * difference(r)
        for r in target
    ]
    return {"inspections": len(selected), **_effect(target, delta)}


def attach(studies: dict):
    for name, scopes in studies.items():
        for scope, s in scopes.items():
            s["bounds"] = bound(s["rows"])
            s["selective"] = summarize_screen(s["rows"], s["screen"])
            if name == "portable":
                continue
            s["transfer"] = {
                donor: transfer(s, other[scope]["policy"])
                for donor, other in studies.items()
                if donor != "portable"
            }
            if abs(s["transfer"][name]["effect_pp"] - s["primary"]["effect_pp"]) > 1e-9:
                raise ValueError("Diagonal transfer must reproduce the original router")
