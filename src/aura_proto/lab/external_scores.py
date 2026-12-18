"""Independent measurements for external single-column decisions. No model choices."""

from __future__ import annotations

import argparse
from pathlib import Path

from threadpoolctl import threadpool_limits

from aura_proto.lab.data import folds
from aura_proto.lab.experiment import environment, measure, read, save, signature
from aura_proto.lab.external_collect import REGISTRY, sha
from aura_proto.lab.external_data import audit, registry, requests, table_for


def identity(spec):
    return {
        "source": spec["sha256"],
        "registry": REGISTRY,
        "scoring": signature("scores"),
        "loader": sha(Path(__file__).with_name("external_data.py")),
        "measurement": sha(Path(__file__)),
    }


def verified(path: Path, spec: dict) -> dict:
    record = read(path)
    if record["signature"] != identity(spec) or record["info"]["id"] != spec["id"]:
        raise ValueError("Score provenance changed")
    if len(record["cases"]) != 6 * len(requests(spec)):
        raise ValueError("Incomplete external measurements")
    return record


def run(data: Path, out: Path):
    if sha(Path(__file__).with_name("holdout.json")) != REGISTRY:
        raise ValueError("Different UCI data registry")
    with threadpool_limits(limits=1):
        for i, spec in registry().items():
            path = out / "scores" / f"{i}.json"
            if not path.exists():
                table, info = table_for(spec, data)
                info["folds"] = audit(table)
                cases = {}
                fit_count = 0
                for part in folds(table.x, table.y):
                    result, count = measure(table, part, requests(spec))
                    fit_count += count
                    cases.update(result)
                save(
                    path,
                    {
                        "signature": identity(spec),
                        "info": info,
                        "fits": fit_count,
                        "cases": cases,
                        "environment": environment("scores"),
                    },
                )
            result = verified(path, spec)
            print(i, len(result["cases"]), "cases", result["fits"], "fits", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(".uci-data"))
    parser.add_argument("--out", type=Path, default=Path("runs/external"))
    args = parser.parse_args()
    run(args.data, args.out)
