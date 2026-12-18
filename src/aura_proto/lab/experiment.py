"""Neutral coordinator. Result files contain decisions or outcomes, never raw tables."""

from __future__ import annotations

import hashlib
import json
import platform
import time
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from threadpoolctl import threadpool_limits

from aura_proto.lab.agent import LocalVoter, Voter, decide, models
from aura_proto.lab.data import DEFAULT_SEED, Table, catalog, digest, folds, read_table
from aura_proto.lab.evidence import ACTIONS, MODELS, Request, describe
from aura_proto.lab.scoring import Evaluator
from aura_proto.oracle.leakage import Fold

PROTOCOL = "public-1"
Tasks = list[tuple[str, str]]


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def save(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".partial")
    temp.write_bytes(
        _canonical({"sha256": hashlib.sha256(_canonical(value)).hexdigest(), "record": value})
        + b"\n"
    )
    temp.replace(path)


def read(path: Path) -> dict:
    payload = json.loads(path.read_bytes())
    if hashlib.sha256(_canonical(payload["record"])).hexdigest() != payload["sha256"]:
        raise ValueError(f"Artifact checksum mismatch: {path.name}")
    return payload["record"]


def case_id(table: Table, fold: Fold, col: str, model: str) -> str:
    return f"{table.source.id}.{fold.index}.{table.x.columns.get_loc(col)}.{model}"


def inspect_cases(t: Table, part: Fold, requests: Tasks, voter: Voter) -> dict:
    """Offline counterfactual measurement asks both questions before any scoring."""
    cases = {}
    for col, task in requests:
        for model in MODELS:
            req = Request.from_header(col, task, model)
            prior = decide(voter, req)
            summary = describe(req, t.x[col].iloc[list(part.train)])
            after = decide(voter, req, summary)
            cases[case_id(t, part, col, model)] = dict(
                column=col,
                fold=part.index,
                request=req.payload(),
                profile=summary,
                schema=asdict(prior),
                summary=asdict(after),
            )
    return cases


def measure(t: Table, part: Fold, requests: Tasks) -> tuple[dict, int]:
    """All actions, whether or not any agent picked them. No access to its answers."""
    score = Evaluator(t, part)
    cases = {}
    for col, task in requests:
        for model in MODELS:
            cases[case_id(t, part, col, model)] = {
                a: score.score(col, task, a, model) for a in ACTIONS[task]
            }
    return cases, score.fits


def signature(kind: str) -> str:
    names = [
        "catalog.json",
        "data.py",
        "evidence.py",
        "experiment.py",
        *(["scoring.py"] if kind == "scores" else ["models.json", "agent.py"]),
    ]
    return hashlib.sha256(
        b"".join(Path(__file__).with_name(n).read_bytes() for n in names)
    ).hexdigest()


def environment(kind: str) -> dict:
    packages = ["scikit-learn", "numpy", "scipy", "liac-arff", "pandas", "threadpoolctl"]
    if kind != "scores":
        packages += ["mlx", "mlx-lm", "transformers"]
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "packages": {pkg: version(pkg) for pkg in packages},
    }


def run_source(t: Table, kind: str, voter: LocalVoter | None = None) -> dict:
    submitted = t.requests()
    measurements = {}
    audit = []
    started = time.monotonic()
    model_before = (voter.computed, voter.input_tokens, voter.seconds) if voter else None
    for part in folds(t.x, t.y):
        if kind == "scores":
            cases, fits = measure(t, part, submitted)
        else:
            if voter is None or voter.name != kind:
                raise ValueError("Wrong local model")
            cases = inspect_cases(t, part, submitted, voter)
            fits = 0
        measurements.update(cases)
        audit.append(
            {
                "fold": part.index,
                "n_train": len(part.train),
                "n_test": len(part.test),
                "test_digest": digest(str(part.test)),
                "fits": fits,
            }
        )
    if len(measurements) != len(submitted) * len(MODELS) * len(audit):
        raise ValueError("Lost or duplicated decision")
    out = {
        "protocol": PROTOCOL,
        "source": asdict(t.source),
        "seed": DEFAULT_SEED,
        "n_rows": len(t.x),
        "original_rows": t.original_rows,
        "kind": kind,
        "folds": audit,
        "cases": measurements,
        "code": signature(kind),
        "environment": environment(kind),
        "utc": datetime.now(UTC).isoformat(),
        "seconds": time.monotonic() - started,
    }
    if voter and model_before:
        n, tok, sec = model_before
        out["inference"] = {
            "revision": voter.revision,
            "computed": voter.computed - n,
            "input_tokens": voter.input_tokens - tok,
            "seconds": voter.seconds - sec,
        }
    return out


def collect(
    kind: str,
    ids: list[int],
    root: Path = Path("runs/public"),
    data: Path = Path(".aura-data"),
    model_dir: Path = Path(".local-models"),
):
    if kind not in ("scores", *models()):
        raise ValueError("Unknown experiment")
    specs = catalog()
    voter = None
    try:
        with threadpool_limits(limits=1):
            for i in ids:
                file = root / kind / f"{i}.json"
                if file.exists():
                    cached = read(file)
                    if (
                        cached["code"] != signature(kind)
                        or cached["kind"] != kind
                        or cached["source"]["id"] != i
                        or cached["protocol"] != PROTOCOL
                    ):
                        raise ValueError(
                            f"Incompatible run at {file}. Choose a fresh output folder."
                        )
                    print(f"{kind} {i} verified existing record", flush=True)
                    continue
                if kind != "scores" and voter is None:
                    voter = LocalVoter(kind, model_dir, root / "choices.sqlite3")
                table = read_table(specs[i], data)
                result = run_source(table, kind, voter)
                save(file, result)
                print(
                    kind,
                    i,
                    table.source.name,
                    len(result["cases"]),
                    "decisions",
                    round(result["seconds"], 2),
                    "s",
                    flush=True,
                )
    finally:
        if voter:
            voter.close()
