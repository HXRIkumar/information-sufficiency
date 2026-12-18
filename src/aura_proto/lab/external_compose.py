"""Fit one independent pipeline per distinct UCI plan, classifier and test fold."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from threadpoolctl import threadpool_limits

from aura_proto.lab.bundle import load_report
from aura_proto.lab.composed import Recorded
from aura_proto.lab.data import folds
from aura_proto.lab.evidence import MODELS
from aura_proto.lab.experiment import environment, read, save
from aura_proto.lab.external_analysis import materialize, whole
from aura_proto.lab.external_collect import AGENTS, sha, verify_input, verify_pair
from aura_proto.lab.external_data import audit, registry, table_for
from aura_proto.lab.external_scores import verified
from aura_proto.lab.portable import Portable
from aura_proto.lab.scoring import Evaluator


def code():
    modules = (
        "external_compose.py",
        "external_analysis.py",
        "composed.py",
        "policy.py",
        "metadata.py",
        "scoring.py",
        "runtime.py",
        "selective.py",
        "analysis.py",
        "external_scores.py",
        "external_data.py",
        "external_collect.py",
        "diagnostics.py",
    )
    return hashlib.sha256(
        b"".join(Path(__file__).with_name(m).read_bytes() for m in modules)
    ).hexdigest()


def sources(folder, spec, token):
    source = spec["id"]
    score_path = folder / "scores" / f"{source}.json"
    scores = verified(score_path, spec)
    inputs = {"scores": sha(score_path), "pilot": token, "source": source, "code": code()}
    agents = {}
    for name in AGENTS:
        path = folder / "choices" / name / f"{source}.json"
        record = verify_pair(path, token, name, spec)
        if record["info"] != scores["info"] or record["cases"].keys() != scores["cases"].keys():
            raise ValueError("Different cases, folds or observations between model and scorer")
        agents[name] = record
        inputs[name] = sha(path)
    return scores, agents, inputs


def load_state(root):
    token = verify_input(root)
    pilot = load_report(root / "pilot")["studies"]
    flags = read(root / "diagnostics" / "metadata.json")["studies"]
    return (
        token,
        {k: pilot[k]["primary"] for k in AGENTS},
        {k: d["policy"] for k, d in flags.items()},
    )


def prepare(spec, score, agents, studies, flags):
    batches = {}
    for part in score["info"]["folds"]:
        f = part["fold"]
        for model in MODELS:
            profiles = None
            for name in AGENTS:
                rows, plans = materialize(
                    spec,
                    name,
                    f,
                    model,
                    studies[name],
                    flags.get(name),
                    agents[name]["cases"],
                    score["cases"],
                    part["n_test"],
                )
                evidence = [(r["id"], r["column"], r["request"], r["profile"]) for r in rows]
                if profiles is not None and profiles != evidence:
                    raise ValueError("Models evaluated on different input profiles")
                profiles = evidence
                batches[f, model, name] = (rows, plans)
    return batches


def fit_batches(table, studies, batches):
    decision_models = {}
    for name in AGENTS:
        if name == "portable":
            decision_models[name] = Portable(studies[name]["weights"])
        else:
            decision_models[name] = Recorded(
                [r for (_, _, a), (rows, _) in batches.items() if a == name for r in rows]
            )
    results = []
    count = 0
    for part in folds(table.x, table.y):
        evaluator = Evaluator(table, part)
        for model in MODELS:
            for name in AGENTS:
                rows, plans = batches[part.index, model, name]
                result = whole(
                    rows, plans, table, part, studies[name], decision_models[name], evaluator
                )
                results.append({**result, "agent": name})
        count += evaluator.fits
    return results, count


def run(root: Path, folder: Path, data: Path, ids: list[int] | None = None):
    token, studies, flags = load_state(root)
    specs = registry()
    selected = list(specs) if ids is None else ids
    if not selected or len(set(selected)) != len(selected) or set(selected) - specs.keys():
        raise ValueError("Select unique UCI IDs in the registry")
    with threadpool_limits(limits=1):
        for i in selected:
            spec = specs[i]
            scores, agents, inputs = sources(folder, spec, token)
            path = folder / "batches" / f"{i}.json"
            if path.exists():
                record = read(path)
                if record["inputs"] != inputs:
                    raise ValueError("Changed UCI measurement files. Use a fresh folder.")
            else:
                t, info = table_for(spec, data)
                info["folds"] = audit(t)
                if scores["info"] != info:
                    raise ValueError("Invalid UCI population")
                batches = prepare(spec, scores, agents, studies, flags)
                results, count = fit_batches(t, studies, batches)
                record = {
                    "inputs": inputs,
                    "results": results,
                    "fits": count,
                    "environment": environment("scores"),
                }
                save(path, record)
            print(i, spec["name"], record["fits"], "pipeline fits", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("results"))
    parser.add_argument("--folder", type=Path, default=Path("runs/external"))
    parser.add_argument("--data", type=Path, default=Path(".uci-data"))
    parser.add_argument("--ids", type=int, nargs="+")
    args = parser.parse_args()
    run(args.root, args.folder, args.data, args.ids)
