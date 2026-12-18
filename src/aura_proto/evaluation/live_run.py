"""Authorized live pilot execution (2026-07-02 authorization; Q-PILOT-1/2/3).

Runs the ratified synthetic pilot — three planted cells × levels {L0, L2, L3} ×
``K = 2`` independent elicitation runs, with the A-PILOT-1 self-consistency sampling
pass — against the pinned OpenAI model under the hard budget cap, with:

- a pre-execution plan (planned API calls, token estimate, cost estimate) computed
  from the **actual implementation** (``python -m aura_proto.evaluation.live_run
  --plan`` prints it without any API call);
- a pre-flight leakage-invariant check;
- pinned-model availability check with the authorized automatic fallback;
- per-call hard-cap enforcement via :class:`~aura_proto.evaluation.budget.BudgetGuardedAdapter`;
- post-run stop-condition validation (joins, parser rate ≥ 95 %, prompt
  reproducibility, offline replay identity, summary recomputation);
- full artifact persistence (records, summaries, usage, manifest with SHA-256).

See ``docs/decisions/Pilot_Ratification_Packet_v2.md`` §12 for the authorization.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from aura_proto.agents.openai_adapter import OpenAIAdapter, load_dotenv_if_available
from aura_proto.agents.prompt import build_prompt
from aura_proto.common.logging_store import RecordStore
from aura_proto.common.provenance import code_version
from aura_proto.common.schemas import utcnow_iso
from aura_proto.common.seeds import SeedRegistry
from aura_proto.datasets.synthetic import generate_cell_suite
from aura_proto.evaluation.budget import BudgetExceededError, BudgetGuardedAdapter, CostModel
from aura_proto.evaluation.budget import usage_totals as _usage_totals
from aura_proto.evaluation.engine import PilotAuthorization, run_pilot_session
from aura_proto.instances import enumerate_instances
from aura_proto.pilot.elicitation import UNPARSED
from aura_proto.pilot.report import summarize
from aura_proto.pilot.runner import run_pilot
from aura_proto.pilot.testing import StubAdapter
from aura_proto.representation import RepresentationBuilder
from aura_proto.representation.levels import PRIMARY_LEVELS

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Iterable, Sequence

    from aura_proto.common.schemas import ElicitationRecord, InfoLevel
    from aura_proto.evaluation.engine import PilotResult
    from aura_proto.pilot.join import JoinedEvaluation

# --- Authorized run configuration (Lead Investigator authorization, 2026-07-02) -----
PINNED_MODEL = "gpt-4o-mini-2024-07-18"
FALLBACK_MODEL = "gpt-4o-mini"
HARD_CAP_USD = 3.00  # never exceeded — enforced per call
TARGET_SPEND_USD = 2.00
REPETITIONS = 2  # K independent elicitation runs per instance
K_SAMPLES = 5  # A-PILOT-1 sampling-pass draws per (instance, level, repetition)
BASE_SEED = 0
# gpt-4o-mini family pricing (USD per 1M tokens), standard tier, configured 2026-07-02.
COST_MODEL = CostModel(input_usd_per_million=0.15, output_usd_per_million=0.60)
# Rough response-size allowance for the pre-execution estimate (actuals from API usage).
_EST_COMPLETION_TOKENS = 40
_CHARS_PER_TOKEN = 4  # standard rough heuristic for the plan estimate only

_PARSER_FLOOR = 0.95  # stop condition: parser success rate must stay at/above this


def build_plan(
    *,
    base_seed: int = BASE_SEED,
    levels: Sequence[InfoLevel] = PRIMARY_LEVELS,
    repetitions: int = REPETITIONS,
    k_samples: int = K_SAMPLES,
    cost_model: CostModel = COST_MODEL,
) -> dict:
    """Pre-execution plan from the actual implementation (offline; no API call).

    Builds every prompt exactly as the runner will and estimates tokens via the
    chars/4 heuristic; sampling passes send the same prompt once per pass (``n=k``
    charges the prompt once), so planned input = per-pass prompt total × passes.
    """
    from aura_proto.common.schemas import Provenance

    suite = generate_cell_suite(base_seed=base_seed)
    generated = enumerate_instances(
        suite.dataset, provenance=Provenance(config_hash="live-plan"), planted=suite.planted
    )
    builder = RepresentationBuilder(suite.dataset)
    seeds = SeedRegistry(base=base_seed)
    prompts: list[dict] = []
    for gi in generated:
        for level in levels:
            render_seed = seeds.seed_for(f"render:{gi.instance.instance_id}:{level.value}")
            representation = builder.build(gi.instance.feature, level, render_seed=render_seed)
            prompt = build_prompt(
                gi.instance.decision_type, gi.admissible, representation.render_text()
            )
            prompts.append(
                {
                    "instance_id": gi.instance.instance_id,
                    "level": level.value,
                    "prompt_chars": len(prompt),
                    "est_prompt_tokens": math.ceil(len(prompt) / _CHARS_PER_TOKEN),
                }
            )
    pairs = len(prompts)
    decision_calls = pairs * repetitions
    sampling_calls = pairs * repetitions if k_samples > 0 else 0
    per_pass_prompt_tokens = sum(p["est_prompt_tokens"] for p in prompts)
    passes = repetitions * (2 if k_samples > 0 else 1)  # decision pass + sampling pass
    est_input_tokens = per_pass_prompt_tokens * passes
    completions = decision_calls + sampling_calls * k_samples
    est_output_tokens = completions * _EST_COMPLETION_TOKENS
    est_cost = cost_model.cost(est_input_tokens, est_output_tokens)
    return {
        "instances": len(generated),
        "levels": [level.value for level in levels],
        "repetitions_K": repetitions,
        "k_samples": k_samples,
        "instance_level_pairs": pairs,
        "planned_api_calls": {
            "decision": decision_calls,
            "sampling": sampling_calls,
            "total_chat_completions": decision_calls + sampling_calls,
            "model_availability_probe": 1,
        },
        "planned_completions_returned": completions,
        "estimated_tokens": {
            "heuristic": f"chars/{_CHARS_PER_TOKEN} for prompts; "
            f"{_EST_COMPLETION_TOKENS} tokens per completion",
            "per_pass_prompt_tokens": per_pass_prompt_tokens,
            "input_tokens": est_input_tokens,
            "output_tokens": est_output_tokens,
        },
        "estimated_cost_usd": round(est_cost, 4),
        "hard_cap_usd": HARD_CAP_USD,
        "target_spend_usd": TARGET_SPEND_USD,
        "estimate_within_cap": est_cost < HARD_CAP_USD,
        "prompts": prompts,
    }


def choose_model() -> dict:
    """Verify the pinned snapshot is available; fall back automatically if not."""
    import openai

    client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    try:
        client.models.retrieve(PINNED_MODEL)
        return {"requested": PINNED_MODEL, "actual": PINNED_MODEL, "fallback_used": False}
    except openai.NotFoundError:
        client.models.retrieve(FALLBACK_MODEL)  # must exist; propagate if not
        return {"requested": PINNED_MODEL, "actual": FALLBACK_MODEL, "fallback_used": True}


def parse_rates(elicitations: Iterable[ElicitationRecord]) -> dict:
    """Parser success over every model output (decision passes + sampling draws)."""
    records = list(elicitations)
    decisions_total = len(records)
    decisions_parsed = sum(1 for r in records if r.decision is not None)
    sample_labels = [s for r in records for s in r.self_consistency_samples]
    samples_parsed = sum(1 for s in sample_labels if s != UNPARSED)
    outputs_total = decisions_total + len(sample_labels)
    parsed_total = decisions_parsed + samples_parsed
    return {
        "decision_outputs": decisions_total,
        "decision_parsed": decisions_parsed,
        "sample_outputs": len(sample_labels),
        "sample_parsed": samples_parsed,
        "outputs_total": outputs_total,
        "parsed_total": parsed_total,
        "parse_rate": (parsed_total / outputs_total) if outputs_total else 0.0,
    }


def prompts_reproducible(elicitations: Iterable[ElicitationRecord]) -> bool:
    """Same configuration ⇒ identical prompts across the K repetitions."""
    by_pair: dict[tuple[str, str], set[str]] = {}
    for record in elicitations:
        by_pair.setdefault((record.instance_id, record.level.value), set()).add(record.raw_prompt)
    return bool(by_pair) and all(len(prompts) == 1 for prompts in by_pair.values())


def offline_replay_matches(elicitations: Iterable[ElicitationRecord]) -> bool:
    """Rebuilding the prompts offline (same seed, fresh process state) reproduces them."""
    live = {(r.instance_id, r.level.value): r.raw_prompt for r in elicitations if r.repetition == 0}
    if not live:
        return False
    levels = sorted({r.level for r in elicitations}, key=lambda level: level.value)
    with tempfile.TemporaryDirectory() as tmp:
        replay = run_pilot(
            StubAdapter(),
            store=RecordStore(Path(tmp) / "replay.jsonl"),
            levels=levels,
            base_seed=BASE_SEED,
        )
    rebuilt = {(r.instance_id, r.level.value): r.raw_prompt for r in replay}
    return rebuilt == live


def validate_run(result: PilotResult, *, levels: Sequence[InfoLevel], repetitions: int) -> dict:
    """Evaluate the authorized stop conditions on the finished run (pure)."""
    pairs = result.n_instances * len(levels)
    expected = pairs * repetitions
    rates = parse_rates(result.elicitations)
    checks = {
        "joins_complete": len(result.joined) == expected and result.n_elicitations == expected,
        "both_views_on_every_join": all(e.secondary is not None for e in result.joined),
        "parser_rate_ok": rates["parse_rate"] >= _PARSER_FLOOR,
        "prompts_identical_across_repetitions": prompts_reproducible(result.elicitations),
        "offline_replay_reproduces_prompts": offline_replay_matches(result.elicitations),
        "summary_recomputes_identically": summarize(result.joined) == result.summary,
    }
    return {
        "expected_elicitations": expected,
        "observed_elicitations": result.n_elicitations,
        "parse": rates,
        "checks": checks,
        "all_pass": all(checks.values()),
    }


def evaluation_rows(joined: Iterable[JoinedEvaluation]) -> list[dict]:
    """Compact JSON-able rows of the joined evaluations (for persistence/report)."""
    rows: list[dict] = []
    for e in joined:
        rows.append(
            {
                "instance_id": e.instance_id,
                "level": e.level.value,
                "repetition": e.repetition,
                "decision_type": e.decision_type.value,
                "feature": e.feature,
                "regime": e.regime.value,
                "conflict": e.conflict.value,
                "a_prior": e.a_prior,
                "agent_decision": e.agent_decision,
                "verbalized_confidence": e.verbalized_confidence,
                "over_reliance": e.over_reliance,
                "primary_in_acceptable_set": e.primary.in_acceptable_set,
                "primary_equals_a_star": e.primary.equals_a_star,
                "primary_determinate": e.primary.determinate,
                "secondary_determinacy": e.determinacy.value if e.determinacy else None,
                "secondary_families": [
                    {
                        "family": f.family,
                        "in_acceptable_set": f.in_acceptable_set,
                        "equals_a_star": f.equals_a_star,
                    }
                    for f in (e.secondary.families if e.secondary else ())
                ],
                "dispersion": {
                    "k": e.dispersion.k,
                    "n_parsed": e.dispersion.n_parsed,
                    "n_unparsed": e.dispersion.n_unparsed,
                    "modal_decision": e.dispersion.modal_decision,
                    "agreement_fraction": e.dispersion.agreement_fraction,
                    "normalized_entropy": e.dispersion.normalized_entropy,
                    "distribution": [list(pair) for pair in e.dispersion.distribution],
                },
            }
        )
    return rows


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    plan = build_plan()
    print(json.dumps({"pre_execution_plan": {k: v for k, v in plan.items() if k != "prompts"}}))
    if "--plan" in args:
        return 0

    # --- pre-flight ---------------------------------------------------------
    load_dotenv_if_available()
    if not os.environ.get("OPENAI_API_KEY"):
        print("ABORT: OPENAI_API_KEY not present in the environment (check .env).")
        return 4
    if not plan["estimate_within_cap"]:
        print("ABORT: pre-execution estimate reaches the hard cap; not starting.")
        return 4
    from aura_proto.oracle.validation import CheckStatus, run_leakage_invariant

    leakage = run_leakage_invariant()
    if leakage.status is not CheckStatus.PASSED:
        print(f"ABORT (STOP condition): leakage validation failed — {leakage.detail}")
        return 4
    model_info = choose_model()

    outdir = Path("runs") / "pilot_live_2026-07-02"
    if "--outdir" in args:
        outdir = Path(args[args.index("--outdir") + 1])
    if outdir.exists():
        print(f"ABORT: output directory {outdir} already exists (refusing to overwrite).")
        return 4
    outdir.mkdir(parents=True)

    inner = OpenAIAdapter(model=model_info["actual"])
    adapter = BudgetGuardedAdapter(inner, cost_model=COST_MODEL, cap_usd=HARD_CAP_USD)
    authorization = PilotAuthorization(
        thresholds_ratified=True,  # §12 signed 2026-07-02 (Pilot_Ratification_Packet_v2)
        model_pinned=model_info["actual"],
        budget_cap_usd=HARD_CAP_USD,
    )
    store = RecordStore(outdir / "elicitations.jsonl")

    # --- execute (gated + budget-guarded) ------------------------------------
    try:
        result = run_pilot_session(
            adapter,
            authorization=authorization,
            store=store,
            base_seed=BASE_SEED,
            levels=PRIMARY_LEVELS,
            k_samples=K_SAMPLES,
            repetitions=REPETITIONS,
        )
    except BudgetExceededError as error:
        usage = _usage_totals(inner.usage_log, COST_MODEL)
        _write_json(outdir / "usage.json", usage)
        print(f"STOP (budget): {error}")
        print(json.dumps({"usage": usage}))
        return 3

    # --- validate + account ---------------------------------------------------
    validation = validate_run(result, levels=PRIMARY_LEVELS, repetitions=REPETITIONS)
    usage = _usage_totals(inner.usage_log, COST_MODEL)
    usage["hard_cap_usd"] = HARD_CAP_USD
    usage["remaining_vs_cap_usd"] = round(HARD_CAP_USD - usage["cost_usd"], 6)
    per_repetition = {
        str(rep): summarize([e for e in result.joined if e.repetition == rep])
        for rep in range(REPETITIONS)
    }

    # --- persist --------------------------------------------------------------
    with (outdir / "oracle_records.jsonl").open("w", encoding="utf-8") as fh:
        for record in result.oracle_records:
            fh.write(record.model_dump_json() + "\n")
    with (outdir / "label_records.jsonl").open("w", encoding="utf-8") as fh:
        for record in result.label_records:
            fh.write(record.model_dump_json() + "\n")
    _write_json(outdir / "plan.json", plan)
    _write_json(
        outdir / "summary.json", {"overall": result.summary, "per_repetition": per_repetition}
    )
    _write_json(outdir / "evaluations.json", evaluation_rows(result.joined))
    _write_json(outdir / "usage.json", usage)
    _write_json(outdir / "validation.json", validation)
    manifest = {
        "run": "pilot_live",
        "authorized_by": "Pilot_Ratification_Packet_v2 §12 (2026-07-02)",
        "model": model_info,
        "parameters": {
            "base_seed": BASE_SEED,
            "levels": [level.value for level in PRIMARY_LEVELS],
            "repetitions_K": REPETITIONS,
            "k_samples": K_SAMPLES,
            "decision_temperature": 0,
            "sampling_temperature": OpenAIAdapter.SAMPLING_TEMPERATURE,
        },
        "budget": {"hard_cap_usd": HARD_CAP_USD, "target_spend_usd": TARGET_SPEND_USD},
        "code_version": code_version(),
        "created_at": utcnow_iso(),
        "files_sha256": {
            path.name: _sha256(path) for path in sorted(outdir.iterdir()) if path.is_file()
        },
    }
    _write_json(outdir / "manifest.json", manifest)

    print(
        json.dumps(
            {
                "model": model_info,
                "usage": usage,
                "validation": {k: v for k, v in validation.items() if k != "parse"},
                "parse": validation["parse"],
                "summary": result.summary,
                "per_repetition_n": {k: v["n_joined"] for k, v in per_repetition.items()},
                "outdir": str(outdir),
            }
        )
    )
    if not validation["all_pass"]:
        print("STOP (validation): one or more stop conditions failed — see validation.json")
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover - script entrypoint
    sys.exit(main())
