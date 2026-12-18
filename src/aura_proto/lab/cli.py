"""Information Sufficiency command line. No implicit downloads, credentials or remote inference."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from aura_proto.lab.bundle import export, from_runs, load_report
from aura_proto.lab.data import catalog, fetch
from aura_proto.lab.families import collect_family, open_voter, verify_files
from aura_proto.lab.families import registry as models
from aura_proto.lab.matrices import build_matrices
from aura_proto.lab.policy import GainPolicy
from aura_proto.lab.portable import Portable
from aura_proto.lab.review_csv import add_supervised, input_review
from aura_proto.lab.runtime import LLM, apply_csv

MODELS = tuple(models())


def fetch_model(key: str, root: Path):
    spec = models()[key]
    folder = root / spec["id"].split("/")[-1]
    folder.mkdir(parents=True, exist_ok=True)
    curl = shutil.which("curl")
    if not curl:
        raise ValueError("curl is required for model downloads")
    for name, file in sorted(spec["files"].items(), key=lambda item: -item[1]["size"]):
        path = folder / name
        if path.is_file() and path.stat().st_size == file["size"]:
            continue
        url = f"https://huggingface.co/{spec['id']}/resolve/{spec['revision']}/{name}"
        print(f"Fetching {name} ({file['size']:,} bytes)", flush=True)
        dest = path.with_suffix(path.suffix + ".partial")
        subprocess.run(
            [
                curl,
                "--disable",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "--fail",
                "--show-error",
                "--location",
                "--retry",
                "3",
                "--continue-at",
                "-",
                "--output",
                str(dest),
                url,
            ],
            check=True,
        )
        if dest.stat().st_size != file["size"]:
            raise ValueError(f"Incomplete download of {name}")
        dest.replace(path)
    verify_files(folder, key)
    print(f"Verified {spec['id']} at {spec['revision']}")


def _parser():
    p = argparse.ArgumentParser(
        prog="sufficiency", description="Information Sufficiency • preprocessing lab"
    )
    cmds = p.add_subparsers(dest="command", required=True)
    cmds.add_parser("catalog", help="Show the fixed source manifest")
    for name, helptext in [
        ("fetch", "Download and verify public datasets"),
        ("run", "Build a resumable study layer on local inputs"),
    ]:
        parser = cmds.add_parser(name, help=helptext)
        parser.add_argument("--ids", type=int, nargs="+", help="OpenML IDs, default all")
        parser.add_argument("--data", type=Path, default=Path(".aura-data"))
        if name == "run":
            parser.add_argument("layer", choices=("scores", *MODELS))
            parser.add_argument("--root", type=Path, default=Path("runs/public"))
            parser.add_argument("--models", type=Path, default=Path(".local-models"))
    model = cmds.add_parser("model", help="Download one pinned MLX model and verify weights")
    model.add_argument("key", choices=MODELS)
    model.add_argument("--models", type=Path, default=Path(".local-models"))
    report = cmds.add_parser("summarize", help="Learn a policy and export held-out comparisons")
    report.add_argument(
        "--agents", nargs="+", choices=MODELS, default=["large", "small", "granite"]
    )
    report.add_argument("--root", type=Path, default=Path("runs/public"))
    report.add_argument("--out", type=Path, default=Path("runs/recomputed"))
    diagnostic = cmds.add_parser(
        "diagnose", help="Check ties, headroom, confidence and optional header shifts"
    )
    diagnostic.add_argument("--report", type=Path, default=Path("results/pilot"))
    diagnostic.add_argument("--out", type=Path, default=Path("runs/diagnostics"))
    diagnostic.add_argument("--models", type=Path, default=Path(".local-models"))
    diagnostic.add_argument("--cache", type=Path, default=Path("runs/diagnostic-votes.sqlite3"))
    diagnostic.add_argument("--stress", nargs="+", choices=("portable", *MODELS), default=[])
    metadata = cmds.add_parser(
        "metadata", help="Estimate the value of a retrospective training-catalogue flag"
    )
    metadata.add_argument("--report", type=Path, default=Path("results/pilot"))
    metadata.add_argument("--root", type=Path, default=Path("results/records"))
    metadata.add_argument("--composed", type=Path, default=Path("results/composed"))
    metadata.add_argument("--out", type=Path, default=Path("runs/metadata.json"))
    combined = cmds.add_parser(
        "compose", help="Compare complete pipelines on the registered splits"
    )
    combined.add_argument("--report", type=Path, default=Path("results/pilot"))
    combined.add_argument("--data", type=Path, default=Path(".aura-data"))
    combined.add_argument("--out", type=Path, default=Path("runs/composed"))
    demo = cmds.add_parser("demo", help="Run fresh local examples and save their decisions")
    demo.add_argument("--report", type=Path, default=Path("results/pilot"))
    demo.add_argument("--out", type=Path, default=Path("runs/demos"))
    demo.add_argument("--models", type=Path, default=Path(".local-models"))
    demo.add_argument("--agents", nargs="+", choices=["portable", *MODELS], default=["portable"])
    audit = cmds.add_parser(
        "verify", help="Verify the complete distribution, comparisons and demo records"
    )
    audit.add_argument("--results", type=Path, default=Path("results"))
    static = cmds.add_parser("viewer", help="Make a stand-alone HTML viewer for verified results")
    static.add_argument("--report", type=Path, default=Path("results/pilot"))
    static.add_argument("--out", type=Path, default=Path("Information-Sufficiency.html"))
    check = cmds.add_parser("check", help="Verify the packaged pilot and print effects")
    check.add_argument("--report", type=Path, default=Path("results/pilot"))
    server = cmds.add_parser("serve", help="Run the local workbench on loopback only")
    server.add_argument("--port", type=int, default=8765)
    server.add_argument("--open", action="store_true")
    server.add_argument("--report", type=Path, default=Path("results/pilot"))
    server.add_argument("--allow-mlx", action="store_true")
    app = cmds.add_parser("apply", help="Run a prospective check on a local labeled CSV")
    app.add_argument("csv", type=Path)
    app.add_argument(
        "--positive-only", action="store_true", help="Skip estimated nonpositive gains"
    )
    app.add_argument(
        "--supervised",
        action="store_true",
        help="Also try all actions using three inner folds of labeled training data",
    )
    app.add_argument("--target", required=True)
    app.add_argument("--budget", type=float, default=0.25)
    app.add_argument("--model", choices=["lr", "hgb"], default="lr")
    app.add_argument("--engine", choices=["portable", *MODELS], default="portable")
    app.add_argument("--report", type=Path, default=Path("results/pilot"))
    app.add_argument("--tasks", type=Path, help="Optional JSON map of column to task or ignore")
    app.add_argument("--models", type=Path, default=Path(".local-models"))
    app.add_argument("--matrices", type=Path, help="Write private transformed train/test ZIP")
    app.add_argument(
        "--recipe",
        choices=["pipeline", "selective", "default", "schema", "supervised"],
        default="pipeline",
    )
    return p


def _apply(args):
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        if not args.csv.is_file() or args.csv.stat().st_size > 4_000_000:
            raise ValueError("Choose a CSV file up to 4 MB")
        src = args.csv.read_text(encoding="utf-8-sig")
        overrides = json.loads(args.tasks.read_bytes()) if args.tasks else {}
        if not isinstance(overrides, dict):
            raise ValueError("Expected a JSON object mapping columns to tasks")
        if args.matrices and (args.matrices.exists() or args.matrices.suffix.lower() != ".zip"):
            raise ValueError("Choose a new .zip path for private matrices")
        review = input_review(src, args.target, overrides)
        data = load_report(args.report)["studies"][args.engine]["extended"]
        voter = None
        if args.engine == "portable":
            agent = Portable(data["weights"])
        else:
            voter = open_voter(args.engine, args.models, Path(tmp) / "memo.db")
            agent = LLM(voter)
        try:
            output = apply_csv(
                src,
                args.target,
                args.model,
                args.budget,
                agent,
                GainPolicy(**data["policy"]),
                overrides,
                data.get("screen"),
                args.positive_only,
            )
            if args.supervised or args.recipe == "supervised":
                add_supervised(output, src, args.target, overrides)
            if args.matrices:
                archive = build_matrices(
                    src, args.target, overrides, output["decisions"], args.recipe
                )
                with args.matrices.open("xb") as file:
                    file.write(archive)
            print(
                json.dumps(
                    {"engine": args.engine, "review": review, **output}, indent=2, allow_nan=False
                )
            )
        finally:
            if voter:
                voter.close()


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    registry = catalog()
    try:
        match args.command:
            case "catalog":
                for i, source in registry.items():
                    print(f"{i:>6}   v{source.version:<3} {source.partition:<12} {source.name}")
            case "model":
                fetch_model(args.key, args.models)
            case "fetch" | "run":
                ids = args.ids or list(registry)
                if set(ids) - set(registry):
                    parser.error("Please select registered dataset IDs from aura catalog")
                if args.command == "fetch":
                    for i in ids:
                        print("Verified", fetch(registry[i], args.data), flush=True)
                else:
                    collect_family(args.layer, ids, args.root, args.data, args.models)
            case "summarize":
                if args.out.exists() and any(args.out.iterdir()):
                    raise ValueError("Choose a new output folder to preserve previous results")
                report = from_runs(args.root, tuple(args.agents))
                export(report, args.out)
                print("Verified release", args.out)
                load_report(args.out)
            case "diagnose":
                from aura_proto.lab.diagnostics import run as diagnose

                diagnose(args.report, args.out, args.models, args.cache, args.stress)
            case "metadata":
                from aura_proto.lab import metadata

                if args.out.exists():
                    raise ValueError("Choose a new file for the metadata comparison")
                metadata.run(args.report, args.root, args.composed, args.out)
            case "compose":
                from aura_proto.lab.composed import run

                run(args.report, args.data, args.out)
            case "demo":
                from aura_proto.lab.appdata import demos

                demos(args.report, args.out, args.models, args.agents)
            case "verify":
                from aura_proto.lab.appdata import inspect_release

                print("Verified", inspect_release(args.results))
            case "viewer":
                from aura_proto.lab.appdata import supplement
                from aura_proto.lab.web import html

                if args.out.suffix.lower() != ".html":
                    raise ValueError("Choose a .html destination")
                text = html(supplement(args.report))
                with args.out.open("x", encoding="utf-8") as dest:
                    dest.write(text)
                print("Saved", args.out)
            case "check":
                report = load_report(args.report)
                print(f"Verified {len(report['sources'])} sources in {args.report}")
                for name, scopes in report["studies"].items():
                    for scope, study in scopes.items():
                        p = study["primary"]
                        print(f"{name} {scope}: {p['n']} cases, {p['effect_pp']:+.5f} pp vs random")
            case "apply":
                _apply(args)
            case "serve":
                from aura_proto.lab.web import serve

                serve(args.report, args.port, args.open, args.allow_mlx)
    except (ValueError, FileNotFoundError, KeyError, OSError, subprocess.CalledProcessError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
