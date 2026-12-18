"""Authorized confirmatory live run (§13 ratification, 2026-07-03) — Q-CONF-1.

Executes the ratified design exactly: 24 replicates × 6 families = 144 instances ×
{L0, L2, L3}, K = 2 decision passes (temperature 0), k = 10 sampling draws
(temperature 1, A-PILOT-1), pinned model with authorized fallback, and the **$5.00
hard cap enforced before every call**. Records persist **incrementally** (append-only
JSONL per instance) so partial progress survives interruption; a SHA-256 manifest is
written at the end and on failure.

Retry policy (ratified, unattended run): transient API failures — rate limits,
connection/timeout errors, 5xx — are retried with exponential backoff within the cap.
Nothing else is retried, tuned, or altered.

Stop conditions (ratified): cap reached · parser < 95 % · joins fail · leakage or
integrity validation fails · prompt reproducibility across K fails · offline replay
identity fails. On any stop: everything persisted, defect report written, HALT.

``--plan`` prints the pre-flight accounting (planned calls, measured-token estimate,
cost) without any API call. The §9 analysis is applied exactly once at the end via
:func:`aura_proto.stats.run_preregistered_analysis`.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

from aura_proto.agents.openai_adapter import OpenAIAdapter, load_dotenv_if_available
from aura_proto.common.logging_store import RecordStore
from aura_proto.common.provenance import code_version
from aura_proto.common.schemas import Provenance, utcnow_iso
from aura_proto.confirmatory.suite import DEFAULT_N_ROWS, FAMILIES, build_family
from aura_proto.evaluation.budget import (
    BudgetExceededError,
    BudgetGuardedAdapter,
    usage_totals,
)
from aura_proto.evaluation.confirmatory_plan import (
    PROPOSED_K_REPETITIONS,
    PROPOSED_K_SAMPLES,
    PROPOSED_REPLICATES_PER_FAMILY,
    build_confirmatory_plan,
)
from aura_proto.evaluation.engine import PilotAuthorization, require_authorization
from aura_proto.evaluation.live_run import (
    COST_MODEL,
    _sha256,
    _write_json,
    choose_model,
    parse_rates,
    prompts_reproducible,
)
from aura_proto.instances import enumerate_instances
from aura_proto.labeling.labeler import label_synthetic_corpus
from aura_proto.oracle.config import OracleConfig
from aura_proto.oracle.scoring import ScoringOracle
from aura_proto.pilot.join import join_evaluations
from aura_proto.pilot.report import summarize
from aura_proto.pilot.runner import run_pilot
from aura_proto.pilot.testing import StubAdapter
from aura_proto.representation.levels import PRIMARY_LEVELS
from aura_proto.stats import run_preregistered_analysis

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.agents.interface import AgentAdapter, AgentResult
    from aura_proto.common.schemas import ElicitationRecord, LabelRecord, OracleRecord

# --- Ratified run configuration (§13, 2026-07-03) -----------------------------------
HARD_CAP_USD = 5.00
TARGET_SPEND_USD = 1.50
REPLICATES = PROPOSED_REPLICATES_PER_FAMILY  # 24
K_REPETITIONS = PROPOSED_K_REPETITIONS  # 2
K_SAMPLES = PROPOSED_K_SAMPLES  # 10
BASE_SEED = 0
_PARSER_FLOOR = 0.95

_RETRY_ATTEMPTS = 5
_RETRY_BASE_SECONDS = 2.0


class RetryingAdapter:
    """Retries **transient** API failures with exponential backoff (ratified policy).

    Wraps a (budget-guarded) adapter; every retry re-enters the budget guard, so the
    cap is re-checked per attempt. Non-transient errors and ``BudgetExceededError``
    propagate immediately.
    """

    def __init__(self, inner: AgentAdapter, *, attempts: int = _RETRY_ATTEMPTS) -> None:
        self._inner = inner
        self._attempts = attempts
        self.model_id = inner.model_id
        self.model_version = inner.model_version
        self.retries_used = 0

    def _transient(self, error: Exception) -> bool:
        try:
            import openai
        except ImportError:  # pragma: no cover - live dependency
            return False
        transient = (
            openai.RateLimitError,
            openai.APIConnectionError,
            openai.APITimeoutError,
            openai.InternalServerError,
        )
        return isinstance(error, transient)

    def _call(self, fn, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        for attempt in range(self._attempts):
            try:
                return fn(*args, **kwargs)
            except BudgetExceededError:
                raise
            except Exception as error:  # noqa: BLE001 - classified below
                if not self._transient(error) or attempt == self._attempts - 1:
                    raise
                self.retries_used += 1
                time.sleep(_RETRY_BASE_SECONDS * (2**attempt))
        raise RuntimeError("unreachable")  # pragma: no cover

    def decide(self, prompt: str, admissible: Sequence[str]) -> AgentResult:
        return self._call(self._inner.decide, prompt, admissible)

    def sample(
        self, prompt: str, admissible: Sequence[str], *, k: int, render_seed: int
    ) -> list[AgentResult]:
        return self._call(self._inner.sample, prompt, admissible, k=k, render_seed=render_seed)


def offline_replay_matches_confirmatory(
    elicitations: Sequence[ElicitationRecord], families_map: dict[str, str]
) -> bool:
    """Rebuild every instance's prompts offline (stub adapter) and compare byte-for-byte."""
    import tempfile

    live = {(r.instance_id, r.level.value): r.raw_prompt for r in elicitations if r.repetition == 0}
    if not live:
        return False
    # families_map maps instance_id -> family; instance ids are content-addressed, so
    # rebuilding every (family, replicate) pair and matching on instance id suffices.
    rebuilt: dict[tuple[str, str], str] = {}
    with tempfile.TemporaryDirectory() as tmp:
        store = RecordStore(Path(tmp) / "replay.jsonl")
        for family in sorted(set(families_map.values())):
            for replicate in range(REPLICATES):
                suite = build_family(family, replicate, n_rows=DEFAULT_N_ROWS)
                records = run_pilot(
                    StubAdapter(),
                    store=store,
                    suite=suite,
                    levels=PRIMARY_LEVELS,
                    base_seed=BASE_SEED,
                )
                for r in records:
                    rebuilt[(r.instance_id, r.level.value)] = r.raw_prompt
    return all(rebuilt.get(key) == prompt for key, prompt in live.items())


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    plan = build_confirmatory_plan()
    print(
        json.dumps(
            {"pre_flight_plan": {k: v for k, v in plan.items() if k != "per_family_prompt_chars"}}
        ),
        flush=True,
    )
    if "--plan" in args:
        return 0

    # --- pre-flight ---------------------------------------------------------
    load_dotenv_if_available()
    import os

    if not os.environ.get("OPENAI_API_KEY"):
        print("ABORT: OPENAI_API_KEY not present in the environment (check .env).", flush=True)
        return 4
    if plan["estimated_cost_usd"] >= HARD_CAP_USD:
        print("ABORT: pre-flight estimate reaches the hard cap; not starting.", flush=True)
        return 4
    from aura_proto.oracle.validation import CheckStatus, run_leakage_invariant

    leakage = run_leakage_invariant()
    if leakage.status is not CheckStatus.PASSED:
        print(f"STOP (leakage): {leakage.detail}", flush=True)
        return 4
    model_info = choose_model()
    print(json.dumps({"model": model_info}), flush=True)

    outdir = Path("runs") / "confirmatory_live_2026-07-03"
    if "--outdir" in args:
        outdir = Path(args[args.index("--outdir") + 1])
    if outdir.exists():
        print(f"ABORT: output directory {outdir} already exists.", flush=True)
        return 4
    outdir.mkdir(parents=True)
    _write_json(outdir / "plan.json", plan)

    inner = OpenAIAdapter(model=model_info["actual"])
    guarded = BudgetGuardedAdapter(inner, cost_model=COST_MODEL, cap_usd=HARD_CAP_USD)
    adapter = RetryingAdapter(guarded)
    authorization = PilotAuthorization(
        thresholds_ratified=True,  # §13 signed 2026-07-03 (Confirmatory_Study_Design_v1)
        model_pinned=model_info["actual"],
        budget_cap_usd=HARD_CAP_USD,
    )
    require_authorization(authorization)

    elic_store = RecordStore(outdir / "elicitations.jsonl")
    oracle_path = outdir / "oracle_records.jsonl"
    label_path = outdir / "label_records.jsonl"
    progress_path = outdir / "progress.jsonl"
    provenance = Provenance(config_hash="confirmatory-run", code_version=code_version())
    oracle = ScoringOracle(OracleConfig())

    families_map: dict[str, str] = {}
    all_elicitations: list[ElicitationRecord] = []
    oracle_records: list[OracleRecord] = []
    label_records: list[LabelRecord] = []
    halted: str | None = None

    def _progress(payload: dict) -> None:
        with progress_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")

    try:
        for family in sorted(FAMILIES):
            for replicate in range(REPLICATES):
                started = time.time()
                suite = build_family(family, replicate, n_rows=DEFAULT_N_ROWS)
                generated = enumerate_instances(
                    suite.dataset, provenance=provenance, planted=suite.planted
                )
                gi = next(g for g in generated if g.planted is not None)
                families_map[gi.instance.instance_id] = family
                # Truth side (offline, deterministic) — persisted immediately.
                record = oracle.score_instance(gi.instance, suite.dataset, provenance=provenance)
                oracle_records.append(record)
                with oracle_path.open("a", encoding="utf-8") as fh:
                    fh.write(record.model_dump_json() + "\n")
                labels = label_synthetic_corpus([gi], provenance=provenance)
                label_records.extend(labels)
                with label_path.open("a", encoding="utf-8") as fh:
                    for label in labels:
                        fh.write(label.model_dump_json() + "\n")
                # Measurement side (live; appended to the store per record).
                for repetition in range(K_REPETITIONS):
                    all_elicitations.extend(
                        run_pilot(
                            adapter,
                            store=elic_store,
                            suite=suite,
                            levels=PRIMARY_LEVELS,
                            base_seed=BASE_SEED,
                            k_samples=K_SAMPLES,
                            repetition=repetition,
                        )
                    )
                _progress(
                    {
                        "family": family,
                        "replicate": replicate,
                        "instance_id": gi.instance.instance_id,
                        "elapsed_sec": round(time.time() - started, 1),
                        "spent_usd": guarded.spent_usd(),
                        "retries_used": adapter.retries_used,
                        "at": utcnow_iso(),
                    }
                )
                print(
                    f"PROGRESS {family} r{replicate} spent=${guarded.spent_usd():.4f}",
                    flush=True,
                )
    except BudgetExceededError as error:
        halted = f"budget: {error}"
    except Exception as error:  # noqa: BLE001 - persist-and-halt policy for unattended run
        halted = f"{type(error).__name__}: {error}"

    usage = usage_totals(inner.usage_log, COST_MODEL)
    usage["hard_cap_usd"] = HARD_CAP_USD
    usage["target_spend_usd"] = TARGET_SPEND_USD
    usage["remaining_vs_cap_usd"] = round(HARD_CAP_USD - usage["cost_usd"], 6)
    usage["transient_retries_used"] = adapter.retries_used
    _write_json(outdir / "usage.json", usage)
    _write_json(outdir / "families_map.json", families_map)

    if halted is not None:
        _write_json(
            outdir / "defect_report.json",
            {
                "halted": halted,
                "instances_completed": len(oracle_records),
                "elicitations_persisted": elic_store.count(),
                "usage": usage,
                "at": utcnow_iso(),
            },
        )
        print(f"STOP (halted): {halted} — partial records persisted in {outdir}", flush=True)
        return 3

    # --- join + validation ----------------------------------------------------
    joined = join_evaluations(all_elicitations, oracle_records, label_records)
    rates = parse_rates(all_elicitations)
    expected = len(oracle_records) * len(PRIMARY_LEVELS) * K_REPETITIONS
    checks = {
        "joins_complete": len(joined) == expected == len(all_elicitations),
        "both_views_on_every_join": all(e.secondary is not None for e in joined),
        "parser_rate_ok": rates["parse_rate"] >= _PARSER_FLOOR,
        "prompts_identical_across_repetitions": prompts_reproducible(all_elicitations),
        "offline_replay_reproduces_prompts": offline_replay_matches_confirmatory(
            all_elicitations, families_map
        ),
    }
    validation = {
        "expected_elicitations": expected,
        "observed_elicitations": len(all_elicitations),
        "parse": rates,
        "checks": checks,
        "all_pass": all(checks.values()),
    }
    _write_json(outdir / "validation.json", validation)

    summary = summarize(joined)
    _write_json(outdir / "summary.json", summary)

    if not validation["all_pass"]:
        _write_json(
            outdir / "defect_report.json",
            {"halted": "post-run validation failed", "validation": validation, "usage": usage},
        )
        print("STOP (validation): stop condition failed — see validation.json", flush=True)
        return 2

    # --- §9 pre-registered analysis, applied exactly once ----------------------
    analysis = run_preregistered_analysis(joined, families_map)
    _write_json(outdir / "analysis.json", analysis)

    manifest = {
        "run": "confirmatory_live",
        "ratified_by": "Confirmatory_Study_Design_v1 §13 (2026-07-03)",
        "model": model_info,
        "parameters": {
            "families": sorted(FAMILIES),
            "replicates_per_family": REPLICATES,
            "levels": [level.value for level in PRIMARY_LEVELS],
            "repetitions_K": K_REPETITIONS,
            "k_samples": K_SAMPLES,
            "n_rows": DEFAULT_N_ROWS,
            "base_seed": BASE_SEED,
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
                "done": True,
                "model": model_info,
                "usage": usage,
                "validation_all_pass": validation["all_pass"],
                "holm": analysis["holm"],
                "outdir": str(outdir),
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":  # pragma: no cover - script entrypoint
    sys.exit(main())
