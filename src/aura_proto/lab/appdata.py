"""Link supplemental records to a single study digest and verify the exported release."""

from __future__ import annotations

import hashlib
import math
import tempfile
from pathlib import Path

from aura_proto.lab.analysis import join
from aura_proto.lab.bundle import load_report
from aura_proto.lab.composed import combine
from aura_proto.lab.experiment import read, save
from aura_proto.lab.families import open_voter
from aura_proto.lab.policy import GainPolicy
from aura_proto.lab.portable import Portable
from aura_proto.lab.review_csv import input_review
from aura_proto.lab.runtime import LLM, apply_csv
from aura_proto.lab.samples import sample

SAMPLES = ("penguins", "phishing", "wine")


def digest(folder: Path):
    return hashlib.sha256((folder / "study.json").read_bytes()).hexdigest()


def linked(path, sha):
    record = read(path)
    if record.get("study") != sha:
        raise ValueError(f"Results in {path.name} do not match this study")
    return record


def supplement(folder: Path) -> dict:
    report = load_report(folder)
    if folder.name != "pilot":
        return report
    root = folder.parent
    sha = digest(folder)
    report["digest"] = sha
    for key, filename in (
        ("diagnostics", "diagnostics/audit.json"),
        ("composed", "composed/summary.json"),
    ):
        path = root / filename
        if path.is_file():
            record = linked(path, sha)
            report[key] = record["studies"]
            if key == "composed":
                report["composed_fits"] = record["fits"]
    metadata = root / "diagnostics" / "metadata.json"
    if metadata.is_file():
        full = linked(metadata, sha)["studies"]
        report["metadata"] = {
            name: {k: v for k, v in values.items() if k not in {"policy", "records"}}
            for name, values in full.items()
        }
    external = root / "external" / "summary.json"
    if external.is_file():
        from aura_proto.lab.external_collect import METADATA, REGISTRY
        from aura_proto.lab.external_data import registry

        check = linked(external, sha)
        if check["registry"] != REGISTRY or check["metadata"] != METADATA:
            raise ValueError("Different holdout registry")
        specs = registry()
        for src in check["sources"]:
            spec = specs[src["id"]]
            if spec["sha256"] != src["sha256"] or src["reference"] != spec["reference"]:
                raise ValueError("Different external source")
            src["reason"] = spec["reason"]
            src["target"] = spec["target"]
        report["external"] = check
    reference = root / "references" / "summary.json"
    if reference.is_file():
        from aura_proto.lab.inner_run import sha as file_digest

        refs = linked(reference, sha)
        if refs["external"] != file_digest(external) or refs["composed"] != file_digest(
            root / "composed" / "summary.json"
        ):
            raise ValueError("Supplementary results do not share the published plans")
        report["references"] = refs["collections"]
        report["exercise"] = {}
        for source, meta in report["sources"].items():
            if meta["partition"] != "evaluation":
                continue
            plans = linked(root / "composed" / "batches" / f"{source}.json", sha)
            for batch in plans["results"]:
                if batch["scope"] != "primary":
                    continue
                agent = batch["agent"]
                examples = report["exercise"].setdefault(agent, [])
                examples.append(
                    {
                        "source": source,
                        "name": meta["name"],
                        "model": batch["model"],
                        "fold": batch["fold"],
                        "columns": batch["columns"],
                        "plans": [
                            [p["actions"], p["balanced_accuracy"], p["multiplicity"]]
                            for p in batch["plans"]
                        ],
                        "scores": {
                            k: batch["policies"][k]["balanced_accuracy"]
                            for k in ["gain", "default", "random"]
                        },
                        "selected": batch["selected"],
                        "allocations": batch["allocations"],
                    }
                )
    suff = root / "diagnostics" / "sufficiency.json"
    control = root / "diagnostics" / "partition.json"
    if suff.is_file() and control.is_file():
        from aura_proto.lab.inner_run import sha as digest_file

        base = linked(suff, sha)
        placebo = read(control)
        if base["external"] != digest_file(external) or placebo["sufficiency"] != digest_file(suff):
            raise ValueError("Mismatched sufficiency artifacts")
        report["sufficiency"] = base["collections"]
        report["partition"] = placebo["collections"]
    report["stress"] = {}
    report["demos"] = {}
    reviews = {}
    for agent in report["studies"]:
        path = root / "diagnostics" / f"{agent}.json"
        if path.is_file():
            data = linked(path, sha)
            if data["agent"] != agent:
                raise ValueError("Header check agent mismatch")
            report["stress"][agent] = {
                scope: {
                    key: {k: v for k, v in info.items() if k != "decisions"}
                    for key, info in conditions.items()
                }
                for scope, conditions in data["results"].items()
            }
        demo = root / "demos" / f"{agent}.json"
        if demo.is_file():
            record = linked(demo, sha)
            if record["agent"] != agent:
                raise ValueError("Example agent mismatch")
            for key in SAMPLES:
                if key not in reviews:
                    src = sample(key)
                    reviews[key] = input_review(src["raw"], src["target"], src["tasks"])
                record["samples"][key]["review"] = reviews[key]
            report["demos"][agent] = record["samples"]
    return report


def demos(folder: Path, out: Path, model_root: Path, names: list[str]):
    report = load_report(folder)
    sha = digest(folder)
    for agent in names:
        params = report["studies"][agent]["extended"]
        path = out / f"{agent}.json"
        if path.exists():
            record = linked(path, sha)
            if record["agent"] != agent:
                raise ValueError("Inconsistent demo")
            print(agent, "verified existing demo", flush=True)
            continue
        with tempfile.TemporaryDirectory() as temp:
            voter = None
            samples = {}
            try:
                if agent == "portable":
                    model = Portable(params["weights"])
                else:
                    voter = open_voter(agent, model_root, Path(temp) / "demo.sqlite3")
                    model = LLM(voter)
                for key in SAMPLES:
                    src = sample(key)
                    before = voter.computed if voter else 0
                    output = apply_csv(
                        src["raw"],
                        src["target"],
                        "lr",
                        0.25,
                        model,
                        GainPolicy(**params["policy"]),
                        src["tasks"],
                        params["screen"],
                    )
                    output["computed_passes"] = voter.computed - before if voter else 0
                    output["input_sha256"] = hashlib.sha256(src["raw"].encode()).hexdigest()
                    samples[key] = output
                    print(
                        agent,
                        key,
                        output["inspections"],
                        output["pipeline"]["balanced_accuracy"],
                        "vs defaults",
                        output["default"]["balanced_accuracy"],
                        flush=True,
                    )
            finally:
                if voter:
                    voter.close()
            save(path, {"study": sha, "agent": agent, "samples": samples})


def inspect_release(root: Path) -> dict:
    folder = root / "pilot"
    report = supplement(folder)
    required = {"large", "granite", "small", "portable"}
    sha = report["digest"]
    for key in ("studies", "diagnostics", "composed", "stress", "demos"):
        if set(report.get(key, {})) != required:
            raise ValueError(f"Incomplete {key} records")
    if set(report.get("metadata", {})) != required - {"portable"}:
        raise ValueError("Incomplete metadata analysis")
    counts = {"sources": len(report["sources"]), "linked_batches": 0, "examples": 0, "pairs": 0}
    batches = []
    total_fits = 0
    for i, source in report["sources"].items():
        if source["partition"] != "evaluation":
            continue
        record = linked(root / "composed" / "batches" / f"{i}.json", sha)
        if record["source"] != int(i):
            raise ValueError("Mismatched composed source")
        batches.extend(record["results"])
        total_fits += record["fits"]
    if total_fits != report["composed_fits"]:
        raise ValueError("Fit count mismatch")
    for agent, scopes in report["studies"].items():
        if agent != "portable":
            joined = join(root / "records", agent)
            counts["pairs"] += len(joined)
            from aura_proto.lab.metadata import compare

            original = scopes["primary"]
            plans = {
                (b["source"], b["fold"], b["model"]): b
                for b in batches
                if b["scope"] == "primary" and b["agent"] == agent
            }
            extra = compare(joined, plans, original)
            saved = linked(root / "diagnostics" / "metadata.json", sha)["studies"][agent]
            if extra["records"] != saved["records"] or any(
                extra[key] != saved[key] for key in ("flags", "inspections", "n", "new_constant")
            ):
                raise ValueError("Metadata analysis differs from recorded allocations")
            for key in (
                "original_reference",
                "new_reference",
                "vs_uniform",
                "vs_original",
                "ties_vs_uniform",
                "whole_vs_uniform",
                "whole_vs_original",
            ):
                if not math.isclose(
                    extra[key]["effect_pp"], saved[key]["effect_pp"], abs_tol=1e-10
                ):
                    raise ValueError("Metadata effect mismatch")
            persisted = {r["id"]: r for r in scopes["extended"]["rows"]}
            for case in joined:
                if case["partition"] != "evaluation":
                    continue
                if any(persisted[case["id"]][k] != v for k, v in case.items()):
                    raise ValueError("Evaluation rows diverge from individual evidence")
        for key in SAMPLES:
            demo = report["demos"][agent][key]
            sha_input = hashlib.sha256(sample(key)["raw"].encode()).hexdigest()
            if (
                sha_input != demo["input_sha256"]
                or len(demo["decisions"]) // 4 != demo["inspections"]
                or len({demo[k]["n"] for k in ("default", "schema", "pipeline", "selective")}) != 1
            ):
                raise ValueError("Demo provenance mismatch")
            counts["examples"] += 1
        checks = linked(root / "diagnostics" / f"{agent}.json", sha)["results"]
        for scope, study in scopes.items():
            declared = study["primary"]
            rows = [r for r in batches if r["scope"] == scope and r["agent"] == agent]
            check = combine(rows)
            counts["linked_batches"] += len(rows)
            summary = report["composed"][agent][scope]
            for name, policy in summary["policies"].items():
                for metric in ("balanced_accuracy", "macro_f1"):
                    if not math.isclose(
                        check["policies"][name][metric], policy[metric], abs_tol=1e-12
                    ):
                        raise ValueError("Composed score mismatch")
            expected = declared["policies"]["gain"]["inspections"]
            if (
                summary["inspections"] != expected
                or sum(len(r["selected"]) for r in rows) != expected
                or sum(len(r["columns"]) for r in rows) != declared["n"]
                or report["diagnostics"][agent][scope]["n"] != declared["n"]
            ):
                raise ValueError("Mismatched populations or inspection costs")
            for r in rows:
                if sum(v["multiplicity"] for v in r["plans"]) != math.comb(
                    len(r["columns"]), len(r["selected"])
                ):
                    raise ValueError("Missing budget allocations")
                avg = (
                    sum(v["balanced_accuracy"] * v["multiplicity"] for v in r["plans"])
                    / r["allocations"]
                )
                if abs(avg - r["policies"]["random"]["balanced_accuracy"]) > 1e-10:
                    raise ValueError("Incorrect random baseline")
            for tag in ("unknown", "code"):
                detail = checks[scope][tag]
                if len(detail["decisions"]) != declared["n"] or detail["inspections"] != expected:
                    raise ValueError("Header shift changed population or budget")
    if "external" not in report:
        raise ValueError("Missing external study")
    from aura_proto.lab.external_report import verify as verify_external

    counts.update(verify_external(root, root / "external"))
    if "references" not in report:
        raise ValueError("Missing labeled search and symmetry checks")
    from aura_proto.lab.reference_report import verify as verify_references

    counts.update(verify_references(root, root / "references"))
    from aura_proto.lab.oracle_stability import verify as verify_oracle_stability
    from aura_proto.lab.partition import verify as verify_partition
    from aura_proto.lab.sufficiency import verify as verify_sufficiency

    counts.update(verify_sufficiency(root, root / "diagnostics" / "sufficiency.json"))
    counts.update(verify_partition(root, root / "diagnostics" / "partition.json"))
    counts.update(verify_oracle_stability(root, root / "diagnostics" / "oracle-stability.json"))
    return counts
