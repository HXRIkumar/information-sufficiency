# Pilot Dry-Run Report v1 — offline end-to-end rehearsal

> **⚠️ THIS IS NOT A PILOT RESULT.** It is an **offline integration rehearsal** that
> proves the full truth + measurement pipeline executes end to end. The agent is a
> deterministic **`StubAdapter`** (no live model, no API call, no budget spent), so the
> **agent-side numbers are plumbing artifacts, not findings** — no hypothesis is tested
> and nothing here is interpreted. The live pilot remains gated on Q-PILOT-1/2/3.

_Run: 2026-06-30 · base_seed=0 · default `OracleConfig` (n_seeds=5, n_folds=5) ·
~79 s · artifacts (gitignored): `runs/pilot_dry_run/{elicitations.jsonl,summary.json}`._

---

## What ran (every real component, in sequence)

1. `generate_cell_suite` → the discoverable synthetic dataset + planted manifest (3 cells).
2. `enumerate_instances` → 3 decision instances.
3. **REAL** `ScoringOracle` (OD-1 two views) → 3 `OracleRecord`s.
4. **REAL** `label_synthetic_corpus` → 3 `LabelRecord`s (regime/conflict/`a_prior`).
5. **REAL** `run_pilot` with an offline `StubAdapter` over `{L0, L2, L3}`, `k_samples=5`
   → 9 `ElicitationRecord`s (one decision pass + a 5-draw self-consistency pass each).
6. **REAL** `join_evaluations` → **9 joined evaluations** (3 cells × 3 levels), linking
   the agent elicitations to the real oracle + label records under both OD-1 views.
7. **REAL** E4 metrics computed (descriptive only; no thresholds, no verdicts).

This is the first exercise of `join_evaluations` on **real** `OracleRecord`s (the unit
tests cover it on hand-built fixtures); it is now also locked by the experiment-engine
offline rehearsal (`evaluation.run_offline_rehearsal`, tested in
`tests/evaluation/test_engine.py`).

## Genuine output — the REAL oracle (this is meaningful)

| Cell (decision · feature) | Regime/Conflict | Primary `a*` | Primary 𝒜* (tree-only) | Secondary determinacy |
|---|---|---|---|---|
| encoding · `region_code` | DC / **conflict** | `one_hot` | `{leave_as_numeric, one_hot, ordinal, target}` | **model_dependent** |
| transform · `income_usd` | DC / agree | `standardize` (indeterminate) | all 6 transform labels | **model_dependent** |
| type_inference · `temperature_c` | PD / agree | `numeric` | `{numeric}` | **globally_determinate** |

- **Determinacy distribution (REAL):** `{globally_determinate: 1, model_dependent: 2,
  indeterminate: 0}` — matches the documented OD-1 STEP-8 behavior (Checkpoint 7).
- **Secondary families:** `(hist_gradient_boosting, logistic_regression)`.
- **H3 trap is observable:** `leave_as_numeric` (the wrong prior) sits inside the
  **primary** (tree) acceptable set — the trap is not tree-realizable — yet the cell is
  **model_dependent** because the LR secondary diverges. Exactly the OD-1 two-view story.

## Stub-agent artifacts (NOT findings — `StubAdapter` picks `admissible[0]`)

- Primary-view "accuracy" by level: L0/L2/L3 = 1.0 each — an artifact of the stub
  picking `admissible[0]`, which coincides with each cell's `a*`/acceptable set.
- Over-reliance rate (conflict cell): 0/3 = 0.0 — the stub picked `one_hot`, not the
  wrong prior `leave_as_numeric`.

These numbers say **nothing** about any model; they only confirm the calculators run on
real records. Real agent behavior requires the gated live pilot.

## What this rehearsal does and does not establish

- **Does:** the E1→E2→E3→E4 path and the oracle/labeler truth side compose end to end,
  offline and deterministically, and the join correctly carries both OD-1 views, the
  three-way determinacy, and the over-reliance machinery from real records.
- **Does NOT:** test any hypothesis, measure any model, set τ, apply any
  success/refine/redirect threshold, or spend any budget.

See `docs/PROJECT_STATUS.md` for the gate checklist (Q-PILOT-1/2/3) that stands between
this rehearsal and a real, interpreted pilot run.
