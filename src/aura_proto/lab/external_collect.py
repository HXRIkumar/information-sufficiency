"""A separately pinned, external source collection. No policy refitting."""

from __future__ import annotations

import argparse
import hashlib
import time
from dataclasses import asdict
from pathlib import Path

from aura_proto.lab.bundle import load_report
from aura_proto.lab.data import folds
from aura_proto.lab.evidence import MODELS, Request, describe
from aura_proto.lab.experiment import case_id, environment, read, save
from aura_proto.lab.external_data import audit, fetch, registry, requests, table_for
from aura_proto.lab.families import family_signature, open_voter
from aura_proto.lab.families import registry as models
from aura_proto.lab.portable import Portable
from aura_proto.lab.runtime import LLM

AGENTS = ("large", "small", "granite", "portable")
PILOT = "cb4d2960ea157a33deeb6afcb4dfc52c3477e01a0d9873b55d5d091d31882dc8"
METADATA = "f91052c2e241ff297c5d1d5a10ec1a9351013ef6a0bf868520cb93ac286b9858"
REGISTRY = "10222f9a0a374d47ba4fbd9d8dbf54570a7cf67b892ec72e871f495fe94b5b79"


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_input(root: Path):
    if (
        sha(root / "pilot" / "study.json") != PILOT
        or sha(root / "diagnostics" / "metadata.json") != METADATA
        or sha(Path(__file__).with_name("holdout.json")) != REGISTRY
        or read(root / "diagnostics" / "metadata.json")["study"] != PILOT
    ):
        raise ValueError("External results require the frozen pilot and catalogue policies")
    return hashlib.sha256((PILOT + METADATA + REGISTRY).encode()).hexdigest()


def fingerprint(agent):
    sources = ["external_collect.py", "external_data.py", "portable.py", "runtime.py"]
    base = family_signature(agent if agent != "portable" else "large")
    return hashlib.sha256(
        base.encode() + b"".join(Path(__file__).with_name(s).read_bytes() for s in sources)
    ).hexdigest()


def paired(t, part, tasks, agent):
    cases = {}
    train = list(part.train)
    for name, task in tasks:
        for model in MODELS:
            req = Request.from_header(name, task, model)
            prior = agent.ask(req)
            profile = describe(req, t.x[name].iloc[train])
            updated = agent.ask(req, profile)
            cases[case_id(t, part, name, model)] = {
                "column": name,
                "fold": part.index,
                "request": req.payload(),
                "profile": profile,
                "schema": asdict(prior),
                "summary": asdict(updated),
            }
    return cases


def signature(token, name, spec):
    return {
        "input": token,
        "agent": name,
        "code": fingerprint(name),
        "id": spec["id"],
        "source": spec["sha256"],
        "revision": models()[name]["revision"] if name != "portable" else PILOT,
    }


def verify_pair(path: Path, token: str, name: str, spec: dict):
    record = read(path)
    if record["signature"] != signature(token, name, spec):
        raise ValueError("External evidence or source changed")
    if len(record["cases"]) != 6 * len(requests(spec)):
        raise ValueError("Missing external choices")
    return record


def collect(root: Path, data: Path, model_root: Path, out: Path, cache: Path, name: str):
    token = verify_input(root)
    pilot = load_report(root / "pilot")
    voter = None
    if name == "portable":
        agent = Portable(pilot["studies"]["portable"]["primary"]["weights"])
    else:
        cache.mkdir(exist_ok=True, parents=True)
        voter = open_voter(name, model_root, cache / f"{name}.sqlite3")
        agent = LLM(voter)
    try:
        for i, spec in registry().items():
            path = out / "choices" / name / f"{i}.json"
            if path.exists():
                verify_pair(path, token, name, spec)
                print(name, i, "verified existing source", flush=True)
                continue
            t, info = table_for(spec, data)
            info["folds"] = audit(t)
            if any(n <= 0 for n in info["missing"].values()):
                raise ValueError("Missing-value request on a complete field")
            tasks = requests(spec)
            before = voter.computed if voter else 0
            start = time.monotonic()
            cases = {}
            for part in folds(t.x, t.y):
                cases.update(paired(t, part, tasks, agent))
            actual = voter.computed - before if voter else 0
            if len(cases) != 6 * len(tasks):
                raise ValueError("Incorrect number of paired decisions")
            save(
                path,
                {
                    "signature": signature(token, name, spec),
                    "info": info,
                    "cases": cases,
                    "actual_passes": actual,
                    "seconds": time.monotonic() - start,
                    "environment": environment(name if voter else "scores"),
                },
            )
            print(name, i, len(cases), "cases", actual, "uncached passes", flush=True)
    finally:
        if voter:
            voter.close()


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("operation", choices=("fetch", "audit", *AGENTS))
    command.add_argument("--root", type=Path, default=Path("results"))
    command.add_argument("--data", type=Path, default=Path(".uci-data"))
    command.add_argument("--out", type=Path, default=Path("runs/external"))
    command.add_argument("--models", type=Path, default=Path(".local-models"))
    command.add_argument("--cache", type=Path, default=Path("runs/external-cache"))
    args = command.parse_args()
    if args.operation in AGENTS:
        collect(args.root, args.data, args.models, args.out, args.cache, args.operation)
        return
    for i, s in registry().items():
        if args.operation == "fetch":
            print("Verified", fetch(s, args.data), flush=True)
        else:
            table, info = table_for(s, args.data)
            checks = audit(table)
            print(i, s["name"], info["n"], "rows", len(checks), "folds", flush=True)


if __name__ == "__main__":
    main()
