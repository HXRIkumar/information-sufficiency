"""Turn auditable run records into a portable data release. No raw table rows."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from threadpoolctl import threadpool_limits

from aura_proto.lab.analysis import (
    difference,
    evaluate,
    inspect_probability,
    join,
    summarize,
)
from aura_proto.lab.data import catalog
from aura_proto.lab.experiment import PROTOCOL, read
from aura_proto.lab.families import registry as model_registry
from aura_proto.lab.portable import portable_study
from aura_proto.lab.selective import attach, fit_screen
from aura_proto.lab.stopping import flexible


def build_report(studies: dict, inventory: dict | None = None) -> dict:
    report = {"protocol": PROTOCOL, "sources": inventory or {}, "studies": {}}
    for name, scopes in studies.items():
        report["studies"][name] = {}
        for s, study in scopes.items():
            data = summarize(study)
            report["studies"][name][s] = {**study, **data}
    return report


def from_runs(root: Path, keys: tuple[str, ...] = ("large", "small", "granite")) -> dict:
    specs = catalog()
    registry = {}
    for i, s in specs.items():
        scores = read(root / "scores" / f"{i}.json")
        registry[str(i)] = {
            "name": "Tree wilt imagery" if i == 40983 else s.name,
            "version": s.version,
            "target": s.target,
            "group": s.group,
            "partition": s.partition,
            "sha256": s.sha256,
            "excluded": list(s.drop),
            "rows": scores["n_rows"],
            "population": scores["original_rows"],
            "cases": len(scores["cases"]),
            "fits": sum(f["fits"] for f in scores["folds"]),
            "scoring_seconds": scores["seconds"],
            "folds": scores["folds"],
        }
    scopes = ("primary", "extended")
    studies = {}
    with threadpool_limits(limits=1):
        design = None
        if not keys or len(set(keys)) != len(keys):
            raise ValueError("Select one or more distinct agents")
        for key in keys:
            inputs = join(root, key)
            observed = [(r["id"], r["request"], r["profile"], r["column"]) for r in inputs]
            if design is not None and design != observed:
                raise ValueError("Agents received different inputs")
            design = observed
            for i in specs:
                a = read(root / key / f"{i}.json")
                registry[str(i)][key] = {**a["inference"], "wall_seconds": a["seconds"]}
            studies[key] = {s: evaluate(inputs, s) for s in scopes}
            for scope in scopes:
                studies[key][scope]["screen"] = fit_screen(
                    [
                        r
                        for r in inputs
                        if r["partition"] == "development"
                        and (scope == "extended" or r["task"] != "transform")
                    ]
                )
        # Same registered requests, profiles and downstream scores. Ignore all LLM outputs.
        studies["portable"] = {s: portable_study(inputs, s) for s in scopes}
        report = build_report(studies, registry)
        attach(report["studies"])
        for choices in report["studies"].values():
            for study in choices.values():
                study["flexible"] = [flexible(study["rows"], pt["budget"]) for pt in study["curve"]]
    report["revisions"] = {
        k: {x: m[x] for x in ("id", "revision")} for k, m in model_registry().items() if k in keys
    }
    report["environment"] = read(root / "scores" / f"{min(specs)}.json")["environment"]
    return report


def export(report: dict, folder: Path):
    folder.mkdir(exist_ok=True, parents=True)
    records = folder / "study.json"
    records.write_text(
        json.dumps(report, allow_nan=False, separators=(",", ":"), sort_keys=True), encoding="utf-8"
    )
    with (
        (folder / "actions.csv").open("w", encoding="utf-8", newline="") as af,
        (folder / "comparisons.csv").open("w", encoding="utf-8", newline="") as cf,
        (folder / "effects.csv").open("w", encoding="utf-8", newline="") as ef,
    ):
        a = csv.writer(af)
        a.writerow(
            [
                "agent",
                "scope",
                "case_id",
                "openml_id",
                "source_group",
                "fold",
                "model",
                "task",
                "column",
                "tag",
                "schema_action",
                "summary_action",
                "schema_confidence",
                "summary_confidence",
                "schema_BA",
                "summary_BA",
                "gain_pp",
                "predicted_pp",
                "inspected",
                "action_at_25",
                "schema_input_tokens",
                "summary_input_tokens",
            ]
        )
        c = csv.writer(cf)
        c.writerow(
            [
                "agent",
                "scope",
                "budget",
                "policy",
                "balanced_accuracy",
                "macro_f1",
                "n",
                "inspections",
                "calls",
                "input_tokens",
            ]
        )
        e = csv.writer(ef)
        e.writerow(["agent", "scope", "budget", "source_group", "gain_policy_minus_random_pp"])
        for agent, scopes in report["studies"].items():
            for name, study in scopes.items():
                for r in study["rows"]:
                    first, last = r["schema"], r["summary"]
                    take = int(inspect_probability(r, "gain", 0.25))
                    a.writerow(
                        [
                            agent,
                            name,
                            r["id"],
                            r["source"],
                            r["group"],
                            r["fold"],
                            r["model"],
                            r["task"],
                            r["column"],
                            r["request"]["tag"],
                            first["action"],
                            last["action"],
                            max(first["probabilities"]),
                            max(last["probabilities"]),
                            r["ba"][first["action"]],
                            r["ba"][last["action"]],
                            100 * difference(r),
                            r["estimated_gain_pp"],
                            take,
                            (last if take else first)["action"],
                            first["tokens"],
                            last["tokens"],
                        ]
                    )
                for item in study["curve"]:
                    for method, m in item["policies"].items():
                        c.writerow(
                            [
                                agent,
                                name,
                                item["budget"],
                                method,
                                m["balanced_accuracy"],
                                m["macro_f1"],
                                item["n"],
                                m["inspections"],
                                m["calls"],
                                m["tokens"],
                            ]
                        )
                    for group, delta in item["groups"].items():
                        e.writerow([agent, name, item["budget"], group, delta])
    _manifest(folder)


_FILES = ("actions.csv", "comparisons.csv", "effects.csv", "study.json")


def _manifest(folder: Path):
    (folder / "checksums.json").write_text(
        json.dumps(
            {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in _FILES},
            indent=2,
        ),
        encoding="utf-8",
    )


def verify_folder(folder: Path):
    manifest = json.loads((folder / "checksums.json").read_text(encoding="utf-8"))
    if set(manifest) != set(_FILES):
        raise ValueError("Incomplete file list")
    for name in _FILES:
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != manifest[name]:
            raise ValueError(f"Release checksum mismatch for {name}")


def load_report(folder: Path) -> dict:
    verify_folder(folder)
    return json.loads((folder / "study.json").read_bytes())
