"""Supplementary checks of ties, available headroom, selective risk and header sensitivity."""

from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from aura_proto.lab.analysis import difference, inspect_probability, interval
from aura_proto.lab.bundle import load_report
from aura_proto.lab.evidence import Request
from aura_proto.lab.experiment import read, save
from aura_proto.lab.families import open_voter
from aura_proto.lab.policy import Context, DecisionSession, GainPolicy
from aura_proto.lab.portable import Portable
from aura_proto.lab.runtime import LLM

CAP = 0.25


def tie_probabilities(scores: list[float], k: int) -> list[float]:
    if not 0 <= k <= len(scores) or not scores or not all(map(math.isfinite, scores)):
        raise ValueError("Invalid capacity or scores")
    if not k:
        return [0.0] * len(scores)
    cutoff = sorted(scores, reverse=True)[k - 1]
    fraction = (k - sum(s > cutoff for s in scores)) / scores.count(cutoff)
    return [fraction if s == cutoff else float(s > cutoff) for s in scores]


def risk_curve(confidences: list[float], acceptable: list[bool]):
    if not confidences:
        raise ValueError("Supply at least one decision")
    bins = defaultdict(list)
    for value, correct in zip(confidences, acceptable, strict=True):
        bins[value].append(int(not correct))
    points = []
    seen = errors = 0
    area = 0.0
    for value, group in sorted(bins.items(), reverse=True):
        seen += len(group)
        errors += sum(group)
        risk = errors / seen
        area += risk * len(group) / len(confidences)
        points.append(
            {"threshold": value, "coverage": seen / len(confidences), "risk": risk, "n": seen}
        )
    return {"aurc": area, "points": points}


def _groups(rows, values):
    groups = defaultdict(lambda: defaultdict(list))
    for row, value in zip(rows, values, strict=True):
        groups[row["group"]][row["source"]].append(value)
    return {
        g: float(np.mean([np.mean(v) for v in sources.values()])) for g, sources in groups.items()
    }


def _batches(rows):
    batches = defaultdict(list)
    for r in rows:
        batches[r["source"], r["fold"], r["model"]].append(r)
    return list(batches.values())


def audit(rows):
    split_ties = slots = inspections = constant = 0
    expectation = {}
    batches = _batches(rows)
    for batch in batches:
        k = math.floor(len(batch) * CAP)
        inspections += k
        scores = [r["estimated_gain_pp"] for r in batch]
        constant += int(len(set(scores)) == 1)
        p = tie_probabilities(scores, k)
        split_ties += int(any(0 < x < 1 for x in p))
        slots += round(sum(x for x in p if 0 < x < 1))
        for r, prob in zip(batch, p, strict=True):
            expectation[r["id"]] = 100 * (prob - k / len(batch)) * difference(r)
    effects = _groups(rows, [expectation[r["id"]] for r in rows])
    out = {
        "n": len(rows),
        "tags": dict(Counter(r["request"]["tag"] for r in rows)),
        "batches": len(batches),
        "constant_batches": constant,
        "split_ties": split_ties,
        "slots_in_ties": slots,
        "inspections": inspections,
        "tie_averaged_minus_random_pp": float(np.mean(list(effects.values()))),
        "tie_interval_pp": interval(list(effects.values())),
        "tie_effects": effects,
        "views": {},
    }
    for view in ("schema", "summary", "default", "routed"):
        actions = []
        for r in rows:
            if view == "routed":
                key = "summary" if inspect_probability(r, "gain", CAP) else "schema"
                actions.append(r[key]["action"])
            elif view == "default":
                actions.append(r["default_action"])
            else:
                actions.append(r[view]["action"])
        regret = [
            100 * (max(r["ba"].values()) - r["ba"][a]) for r, a in zip(rows, actions, strict=True)
        ]
        data = {
            "mean_regret_pp": float(np.mean(list(_groups(rows, regret).values()))),
            "within_pp": {str(t): sum(d <= t + 1e-10 for d in regret) for t in [0, 0.1, 0.5, 1]},
        }
        if view in {"schema", "summary"}:
            data["risk"] = risk_curve(
                [max(r[view]["probabilities"]) for r in rows], [d <= 0.5 + 1e-10 for d in regret]
            )
        out["views"][view] = data
    return out


def stress(study: dict, agent, tag: str):
    if tag not in {"unknown", "code"}:
        raise ValueError("Use a registered hint condition")
    rows = study["rows"]
    router = GainPolicy(**study["policy"])
    tested = []
    for batch in _batches(rows):
        contexts = []
        for row in batch:
            req = Request(row["task"], row["model"], tag)
            contexts.append(Context(row["id"], req, agent.ask(req)))
        session = DecisionSession(contexts, router.predict(contexts), CAP)
        for c, r in zip(contexts, batch, strict=True):
            selected = c.handle in session.selected
            choice = c.prior
            if selected:
                choice = agent.ask(
                    c.request, session.inspect(c.handle, lambda row=r: row["profile"])
                )
            old_selected = bool(inspect_probability(r, "gain", CAP))
            before = r["summary" if old_selected else "schema"]["action"]
            tested.append(
                {
                    "id": c.handle,
                    "source": r["source"],
                    "group": r["group"],
                    "tag_changed": r["request"]["tag"] != tag,
                    "original": before,
                    "selected": selected,
                    "selection_changed": selected != old_selected,
                    "original_selected": old_selected,
                    "action": choice.action,
                    "impact_pp": 100 * (r["ba"][choice.action] - r["ba"][before]),
                }
            )
        if session.remaining:
            raise ValueError("Unused permits")

    def count(key):
        return sum(r[key] for r in tested)

    if count("selected") != count("original_selected"):
        raise ValueError("Unmatched budgets")
    impact = _groups(tested, [r["impact_pp"] for r in tested])
    return {
        "n": len(tested),
        "groups": impact,
        "effect_pp": float(np.mean(list(impact.values()))),
        "interval_pp": interval(list(impact.values())),
        "hints_changed": count("tag_changed"),
        "inspections": count("selected"),
        "selection_changed": count("selection_changed"),
        "action_changed": sum(r["original"] != r["action"] for r in tested),
        "decisions": tested,
    }


def run(report_dir: Path, out: Path, weights: Path, cache: Path, agents: list[str]):
    report = load_report(report_dir)
    sha = hashlib.sha256((report_dir / "study.json").read_bytes()).hexdigest()
    names = ("diagnostics.py", "policy.py", "evidence.py", "agent.py", "portable.py", "families.py")
    code = hashlib.sha256(
        b"".join(Path(__file__).with_name(n).read_bytes() for n in names)
    ).hexdigest()
    summary = {}
    for name, scopes in report["studies"].items():
        summary[name] = {k: audit(v["rows"]) for k, v in scopes.items()}
        print(name, "primary", summary[name]["primary"]["split_ties"], "split ties", flush=True)
        if name not in agents:
            continue
        path = out / f"{name}.json"
        if path.is_file():
            record = read(path)
            if (record["study"], record["code"], record["agent"]) != (sha, code, name):
                raise ValueError("Incompatible header test results. Choose a new output folder.")
            continue
        voter = None
        try:
            if name != "portable":
                voter = open_voter(name, weights, cache)
            results = {}
            for scope, study in scopes.items():
                agent = LLM(voter) if voter else Portable(study["weights"])
                results[scope] = {}
                for tag in ("unknown", "code"):
                    check = stress(study, agent, tag)
                    results[scope][tag] = check
                    print(
                        name,
                        scope,
                        tag,
                        check["action_changed"],
                        "changed",
                        check["effect_pp"],
                        flush=True,
                    )
            save(path, {"study": sha, "code": code, "agent": name, "results": results})
        finally:
            if voter:
                voter.close()
    save(out / "audit.json", {"study": sha, "code": code, "studies": summary})
    return summary
