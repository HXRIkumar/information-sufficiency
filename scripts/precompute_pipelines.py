"""Precompute selected independent datasets ahead of the main composition pass.

Use nonoverlapping ID sets per worker. Each batch runs the identical scoring
function and records the study digest. The ordinary 'aura compose' pass validates
and aggregates all registered outputs. It remains the default reproducer.
"""

from __future__ import annotations

import argparse
import hashlib
import tempfile
from pathlib import Path

from threadpoolctl import threadpool_limits

from aura_proto.lab import composed
from aura_proto.lab.bundle import load_report
from aura_proto.lab.data import catalog, digest, folds, read_table
from aura_proto.lab.evidence import MODELS
from aura_proto.lab.experiment import read, save
from aura_proto.lab.portable import Portable
from aura_proto.lab.scoring import Evaluator


def precompute(report_dir: Path, data: Path, out: Path, ids: list[int]):
    registry = catalog()
    if any(i not in registry or registry[i].partition != "evaluation" for i in ids):
        raise ValueError("Only registered evaluation sources are permitted")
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
        b"".join(Path(composed.__file__).with_name(n).read_bytes() for n in names)
    ).hexdigest()
    producer = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    out.mkdir(parents=True, exist_ok=True)
    models = {}
    for agent, scopes in report["studies"].items():
        for scope, study in scopes.items():
            models[agent, scope] = (
                Portable(study["weights"])
                if agent == "portable"
                else (composed.Recorded(study["rows"]))
            )
    with threadpool_limits(limits=1):
        for i in ids:
            target = out / "batches" / f"{i}.json"
            if target.exists():
                prior = read(target)
                if (prior["code"], prior["source"], prior["study"]) != (code, i, sha):
                    raise ValueError("Incompatible existing run")
                continue
            table = read_table(registry[i], data)
            rows = []
            fits = 0
            for fold in folds(table.x, table.y):
                ref = report["sources"][str(i)]["folds"][fold.index]
                if ref["test_digest"] != digest(str(fold.test)):
                    raise ValueError("Input split changed")
                ev = Evaluator(table, fold)
                for (agent, scope), voter in models.items():
                    s = report["studies"][agent][scope]
                    for model in MODELS:
                        batch = [
                            r
                            for r in s["rows"]
                            if (r["source"], r["model"], r["fold"]) == (i, model, fold.index)
                        ]
                        if batch:
                            result = composed._batch(batch, table, fold, model, s, voter, ev)
                            rows.append({"agent": agent, "scope": scope, **result})
                fits += ev.fits
                print(f"{i} completed fold {fold.index + 1}, {fits} fits", flush=True)
            payload = {
                "study": sha,
                "source": i,
                "code": code,
                "producer": producer,
                "fits": fits,
                "results": rows,
            }
            target.parent.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                stage = Path(tmp) / "part.json"
                save(stage, payload)
                if not target.exists():
                    target.hardlink_to(stage)
                stored = read(target)
                if stored["results"] != read(stage)["results"] or stored["fits"] != fits:
                    raise ValueError("Unexpectedly different results for the same dataset")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", type=int, nargs="+")
    parser.add_argument("--report", type=Path, default=Path("results/pilot"))
    parser.add_argument("--data", type=Path, default=Path(".aura-data"))
    parser.add_argument("--out", type=Path, default=Path("runs/composed"))
    args = parser.parse_args()
    precompute(args.report, args.data, args.out, args.ids)
