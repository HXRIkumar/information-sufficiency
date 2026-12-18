# Morning Report — OD-1 Implementation (2026-06-27)

**ACTION REQUIRED — ratify the LR harness in `docs/decisions/OD-1_harness.md` before treating OD-1 results as final.** (It is implemented and tested but marked provisional; the morning's first decision is to approve or amend it. Two small interpretation calls ride along with it — see Q-OD-1.)

---

## 1. Executive summary

Implemented Research Decision **OD-1** (D1–D3) on the truth-side oracle: a
**heterogeneous downstream family set** (HistGradientBoosting primary + L2-regularized
Logistic Regression in a fixed harness secondary; **RandomForest removed** from the
correctness set, kept only as an off-by-default probe), and **two separate,
never-merged correctness views** — a **primary (tree-only)** headline and a
**secondary {HistGB, LR}** heterogeneity analysis with a **three-way determinacy
taxonomy** (globally_determinate / model_dependent / indeterminate). D4/D5 are
recorded in OD-1.md as pilot guardrails with **no runtime enforcement**.

The repo is green: `ruff check` ✅, `ruff format --check` ✅, **pytest 274 passed**,
independence guard ✅, leakage tests ✅. The primary view is byte-for-byte the
pre-OD-1 behaviour (HistGB-only), so **U9/V1 do not regress** and the acceptance
report stays `accepted=True`.

## 2. Files changed

- `src/aura_proto/common/schemas.py` — additive: `SecondaryDeterminacy`,
  `FamilyResult`, `SecondaryView`; `OracleRecord` gains `primary_view`/`secondary_view`
  (flat fields = primary headline, unchanged). `common/__init__.py` re-exports.
- `src/aura_proto/oracle/config.py` — `secondary_family` → `logistic_regression`;
  `robustness_probe_family` (off by default).
- `src/aura_proto/oracle/downstream.py` — L2-LR factory; per-fold **assemble once,
  fit each family**; `ScoreBundle.per_seed_by_family` (correctness families, primary
  metric for both); RF demoted to optional aggregate probe; `correctness_specs`/`probe_spec`.
- `src/aura_proto/oracle/scoring.py` — per-family τ → `FamilyResult`; two separate
  views; `classify_secondary`.
- `src/aura_proto/oracle/verification.py` — `SyntheticCheck.secondary_determinacy`;
  `determinacy_distribution`; round-trip still judged on the primary view.
- `src/aura_proto/oracle/acceptance.py` — `od1_determinacy_distribution` helper.
- `src/aura_proto/oracle/__init__.py` — exports.
- **New docs:** `docs/decisions/OD-1_harness.md` (**provisional**). Updated:
  `questions.md` (Q-OD-1), `implementation_decisions.md`, `checkpoints.md` (Cp 7),
  this report. (`OD-1.md` Status-line phrasing fix committed separately as `0a817e6`.)
- **Tests:** `tests/oracle/test_od1.py` (new, 10) + updates to `test_config.py`,
  `test_downstream.py`.
- **Untouched (frozen):** leakage guard, τ semantics, labeler logic, `OD-1.md` body;
  oracle/labeling still import no agent code.

## 3. Cell-behaviour table (synthetic cell suite, 5 seeds × 5 folds — no tuning)

| Cell (decision_type) | PRIMARY (tree-only): det / a\* | SECONDARY {HistGB, LR}: class + per-family acceptable | Corr(planted) |
|---|---|---|---|
| PD-agree (type_inference) | **True** / `numeric` | **globally_determinate** — HistGB {numeric}; LR {numeric} | 1 |
| DC-agree (transform) | **False** (trees tie) / `standardize` | **model_dependent** — HistGB indeterminate {all 6}; **LR determinate** a\*=`log`, {log,none,power,quantile,standardize} | 1 |
| DC-conflict (encoding) | **True** / `one_hot` | **model_dependent** — HistGB {leave_as_numeric, one_hot, ordinal, target}; **LR {one_hot}** (drops `leave_as_numeric`) | 1 |

Observed == expected (STEP 8): the transform cell, indeterminate under trees, becomes
determinate under LR; the encoding-conflict cell surfaces as model-dependent
(`one_hot` vs `leave_as_numeric` diverge between families). No cell or harness was
tuned to force this. `conflict_strength`/`n_categories`/`difficulty` remain tunable.

## 4. Validation results

- `ruff check .` → **All checks passed**; `ruff format --check .` → clean.
- `pytest` → **274 passed** (~78 s); +10 vs the 264 baseline.
- `build_phase4b_acceptance_report().accepted` → **True**; pending gates: **none**
  (only non-gate pilot checks V4–V7 remain).
- OD-1 secondary determinacy distribution over the cells: **{model_dependent: 2,
  globally_determinate: 1}**.
- Coverage: oracle package **95%**, `common/schemas.py` 99%, whole package **98%**.

## 5. questions.md entries added

- **Q-OD-1** (awaiting ratification, non-blocking): (1) per-family correctness uses
  the **primary metric (balanced accuracy) for both families** so model-dependence
  isn't confounded with metric; (2) the **"exactly one family determinate" → model_dependent**
  edge-case classification (matches STEP-8, not literally in D3's three iff-clauses).
- Q-4B-5 / Q-4B-6 are now **realized** by the OD-1 implementation (the LR family makes
  the transform/encoding decisions observable); their resolution notes point to OD-1.

## 6. Remaining TODOs (for the pilot / later phases)

- **Ratify the LR harness** (`OD-1_harness.md`) and the Q-OD-1 interpretations.
- **Q-4B-1 (τ calibration):** `(α, δ)` stay pilot-deferred; `TauConfig.calibrated=False`,
  synthetic δ≈0. Set from the pilot variance characterization before any confirmatory run.
- **V7 determinate-population re-characterization:** with the secondary view live, the
  determinate-instance population must be re-characterized at the pilot (OD-1 risk).
- **D4 pre-registration:** ≥1 H3 trap data-contingent under the primary (tree-only) view
  must be pre-registered before the pilot; D5 bars "does H3 fire?" as a family-selection
  criterion. (Guardrails for humans — not code.)
- **Q-5-1 (LLM API access):** Phase 5 agent remains blocked.
- **Q5 (real-arm `a_prior` wording):** still deferred behind `NotImplementedPriorEngine`.
- macro-F1 per-family sensitivity reporting: deferred (declared, not gating).

## 7. Suggested next step

Ratify (or amend) the harness + Q-OD-1, then tag. Phase 5 (agent/experiment engine)
remains the next subsystem and is still gated on LLM API access (Q-5-1) — not started.

The repository is releasable and green. **Do not treat OD-1 numbers as final until the
harness is ratified.**
