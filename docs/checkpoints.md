# Checkpoints

Each entry is a completed, verified subsystem left in a releasable state.

---

## Checkpoint 1 — Phase 3: Information Representation

- **Timestamp:** 2026-06-27 (prior overnight session)
- **Completed modules:** `representation/levels.py`, `representation/builder.py`.
- **Commit-ready summary:** Deterministic `R_L0..R_L4` representation builder; pure
  function of `(dataset, feature, level, render_seed)`; storage-dtype-only rendering
  (no `logical_type` leak); evidence boundary + primary/secondary level metadata.
- **Tests:** 35 (levels 6, builder 27, instance-integration 2).
- **Coverage:** representation modules 97%.
- **Next planned subsystem:** Phase 4A oracle foundations.

---

## Checkpoint 2 — Phase 4A: Oracle Foundations

- **Timestamp:** 2026-06-27 (this session)
- **Completed modules:**
  - `oracle/leakage.py` — **leakage guard** (Fold, DataView, DataDependentStep,
    LeakageGuard, make_folds); train/test isolation guaranteed structurally + audited.
  - `common/schemas.py` — oracle data structures (`OracleRecord`, `CandidateScore`,
    `RegimeSensitivityEntry`, `IndeterminacyReason`).
  - `oracle/candidates.py` — oracle-side candidate enumeration over the frozen
    Phase 2 taxonomy (no duplication).
  - `oracle/config.py` — `OracleConfig`/`TauConfig`/`DownstreamConfig` placeholders
    (τ pilot-deferred; HistGradientBoosting/RandomForest, balanced acc/macro F1).
  - `oracle/interfaces.py` — `DownstreamProcedure`/`Metric` contracts + a
    refusing `NotImplementedDownstream`.
  - `oracle/core.py` — `Oracle` skeleton: pre-scoring records; `score_instance`
    refuses (gated by `scoring_enabled`).
  - `oracle/validation.py` — acceptance-gate framework (U1–U15, V1–V8) with a live
    leakage check; reports `accepted=False` + pending gates.
  - `config/oracle.yaml` — example inert config.
- **Commit-ready summary:** Oracle foundations per Phase 4A scope. Leakage guard
  implemented and exhaustively tested **first**; train/test isolation guaranteed.
  No downstream training, scoring, τ, optimization, caching, or experiment
  execution (all Phase 4B).
- **Tests:** 41 new (leakage 13, schemas 5, candidates 5, config 7, interfaces 2,
  core 5, validation 4). **173 total, all passing.**
- **Coverage:** oracle modules 99%; whole package 99%.
- **Validation:** `ruff check` ✅ · `ruff format --check` ✅ · independence guard ✅
  (oracle imports no agent code).
- **Next planned subsystem:** Phase 4B (blocked — see `docs/questions.md`
  Q-4B-1/2/3) or the labeler (blocked — Q-LABEL-1). **Stopped here** at the
  4A→4B checkpoint pending those decisions.

---

## Checkpoint 3 — Phase 4B: Oracle Scoring (E-1…E-7)

- **Timestamp:** 2026-06-27 (this session)
- **Completed modules:**
  - `oracle/transforms.py` (E-1) — leakage-safe `DecisionTransform` for **all 27**
    `A_t` labels (imputation/encoding/transform/outlier/type-inference).
  - `oracle/pipeline.py` (E-1) — reference pipeline + fold matrix assembly; all
    fitting via the leakage guard.
  - `oracle/downstream.py` (E-2) — 𝔇 over HistGradientBoosting + RandomForest,
    balanced-accuracy + macro-F1, repeated stratified k-fold (paired per seed).
  - `oracle/tau.py` (E-3) — one-sided paired indifference test + Holm → acceptable
    set + determinacy.
  - `oracle/scoring.py` + `oracle/cache.py` (E-4) — `ScoringOracle` emitting a
    populated `OracleRecord`; content-addressed leaf cache.
  - `oracle/verification.py` (E-5/E-6) — synthetic round-trip + regime sensitivity.
  - `oracle/acceptance.py` (E-7) — Phase 4B acceptance battery.
  - `common/schemas.py` — `LabelRecord`/`LabelSource` (additive).
  - `pyproject.toml` — scikit-learn/scipy/numpy added.
- **Commit-ready summary:** The correctness oracle is implemented end-to-end on top
  of the Phase 4A leakage guard: it applies decisions train-fold-only, scores held-
  out Q with two model families, selects `a*` and the τ acceptable set, and emits an
  immutable record. Verified on a constructed discoverable fixture (the degenerate
  decision is correctly excluded). `score_instance` no longer refuses (in the new
  `ScoringOracle`; the frozen 4A `Oracle` is untouched).
- **Tests:** leakage(13) + transforms(38, incl. all-labels parametrized) +
  pipeline(6) + downstream(6) + tau(6) + scoring(8) + verification(5) +
  acceptance(4) + schemas/candidates/config/core/interfaces (carried).
- **Coverage:** oracle package ~95–100% per module (transforms 95%).
- **Acceptance:** `build_phase4b_acceptance_report().accepted == False`, pending
  gates `U9`, `V1` only (synthetic discoverability — Q-4B-4). All other U/V checks
  PASSED or characterised.
- **Next planned subsystem:** truth-side labeler (F1/F2).

---

## Checkpoint 4 — Phase 4 Labeler (F1/F2, partial)

- **Timestamp:** 2026-06-27 (this session)
- **Completed modules:** `labeling/labeler.py` (synthetic-construction labels,
  real-arm derivation given `a_prior`, expert ingestion), `labeling/reliability.py`
  (Cohen's/Fleiss' κ + floor), `labeling/priors.py` (prior-engine interface;
  wording deferred Q5).
- **Commit-ready summary:** ρ/κ are assigned independently of the agent (guard
  passes). Synthetic ρ/κ come from planted truth; real-arm κ/ρ derive from
  `a_prior` vs `a*` + the DC-signal with `conflict ⟹ DC` enforced. The schema-only
  `a_prior` rule wording is the only deferred piece (Q5), isolated behind
  `NotImplementedPriorEngine`.
- **Tests:** labeler(7) + reliability(6).
- **Coverage:** labeling package 87–100% per module.
- **Next planned subsystem:** Phase 5 (agent) — **blocked** on LLM API access
  (Q-5-1). Session stops here.

---

## Checkpoint 5 — Synthetic discoverability + planted a_prior (Q-4B-4 / Q-LABEL-1)

- **Timestamp:** 2026-06-27 (this session) · two additive changes in
  `datasets/synthetic.py` (+ synthetic-arm labeler), plus verification/acceptance wiring.
- **Task 1 — discoverable cells:** `generate_cell_suite` now computes the target as a
  deterministic-plus-noise **function of the features** under their planted-correct
  treatments, with tunable `conflict_strength`, `n_categories`, `difficulty` (defaults
  K=8, N=400). Leakage-free, seed-deterministic (`derive_seed`). Result: the PD-agree
  (type_inference) and DC-conflict (encoding) cells flip from indeterminate →
  **DETERMINATE**, and every planted decision is found correct (`Corr=1`).
- **Task 2 — planted a_prior:** additive `a_prior` field on `PlantedTruth` (validated:
  agree ⟹ a_prior == known_correct; conflict ⟹ a_prior != known_correct). The
  synthetic-arm labeler (`label_synthetic`) now emits ρ/κ/a_prior.
- **Oracle acceptance:** `build_phase4b_acceptance_report().accepted == True`;
  **U9 and V1 now PASS**; only the non-gate pilot checks V4–V7 remain.
- **Honest caveats logged (not failures):** DC-agree transform cell stays
  indeterminate under trees (monotonic invariance, Q-4B-5); the DC-conflict H3 trap
  (schema-prior genuinely wrong) is not tree-realizable (Q-4B-6) — both need a
  downstream-family decision (revisit Q8), surfaced not invented.
- **Tests:** +10 (planted a_prior validation, cell a_prior + tunable conflict, labeler
  a_prior, `test_synthetic_roundtrip` proof [module-scoped], acceptance now accepted).
  **264 total, all passing.**
- **Frozen phases untouched:** no changes to oracle scoring / leakage guard / tau /
  labeler real-arm logic. One Phase 3 test magic-number updated (region cardinality
  5→8) to track the new default.
- **Next planned subsystem:** Phase 5 (agent) — still blocked on LLM API access (Q-5-1).

---

## Checkpoint 6 — OD-1 frozen (documentation only)

- **Timestamp:** 2026-06-27 · docs-only (no `src/`, no `tests/`, no behavior change).
- **What:** Froze **Research Decision OD-1** (`docs/decisions/OD-1.md`) — heterogeneous
  downstream oracle family set (HistGradientBoosting primary + L2-regularized Logistic
  Regression in a fixed declared harness secondary; RandomForest demoted to optional
  probe) and **family-relative correctness** with a three-way determinacy taxonomy
  (globally determinate / model-dependent / indeterminate), plus the D2/D4/D5 guards.
- **Cross-references added (additive, dated):** Oracle Design v1 (§5/§11-T1),
  Methodology v1 (§15), Experiment Specification v1 (E-3/H3), Research Specification v1
  (H3 scope) — each under a new "## Amendments" note pointing to OD-1; Research
  Decisions v1 changelog; `docs/decisions/README.md` index/changelog.
- **Bookkeeping:** Q-4B-5 and Q-4B-6 marked RESOLVED by OD-1; the prior downstream
  family choice (Q-4B-3) marked superseded-in-part (RandomForest → L2-LR). The frozen
  Research Decision **Q8 (agent model families M) is unchanged** — the "Q8" naming
  collision is logged as Q-DOC-1 for the lead.
- **Verification:** only `docs/` changed; `ruff check`, `ruff format --check`, `pytest`
  unchanged-and-green (no code touched). Committed as a docs-only commit; **not tagged**
  (left to the lead after review).
- **Not started:** no implementation of OD-1 (the L2-LR secondary family / three-way
  taxonomy in `src/`) — that is a future code task, awaiting review.

---

## Checkpoint 7 — OD-1 implemented (heterogeneous downstream + two-view family-relative correctness)

- **Timestamp:** 2026-06-27 (this session) · code + tests + supporting docs.
- **What:** Implemented Research Decision OD-1 (`docs/decisions/OD-1.md`) D1–D3:
  - **D1** heterogeneous correctness-defining families: HistGradientBoosting (primary)
    + L2-LR in the OD-1 harness (secondary); **RandomForest removed** from the
    correctness set (optional off-by-default probe that never feeds a*).
  - **D2** two **separate** views in `OracleRecord`: primary (HistGB-only, the
    headline = top-level fields + `primary_view`) and `secondary_view` ({HistGB, LR});
    never merged.
  - **D3** per-family a*/acceptable/determinacy + three-way `SecondaryDeterminacy`
    (globally_determinate / model_dependent / indeterminate) via `classify_secondary`.
  - **D4/D5** recorded in OD-1.md as pilot guardrails — **no runtime enforcement**
    (no code selects families/cells by "does H3 fire").
- **Harness:** `docs/decisions/OD-1_harness.md` — **PROVISIONAL, awaiting ratification**.
  Contamination-free by construction (studied feature untouched by the harness).
- **STEP-8 synthetic behavior (≥5 seeds), no tuning:** PD-agree → globally_determinate;
  DC-agree (transform) → model_dependent (indeterminate under trees, determinate under
  LR); DC-conflict (encoding) → model_dependent (LR excludes `leave_as_numeric`, the
  H3 trap surfaces). Determinacy distribution {model_dependent: 2, globally_determinate: 1}.
- **Tests:** +10 (`test_od1.py`: classifier ×4, harness contamination ×2, two-views,
  per-family divergence, RF-excluded, plus updated config/downstream). **274 total, all
  passing.** Independence guard ✅, leakage tests ✅, synthetic round-trip ✅ (primary view).
- **Acceptance:** `build_phase4b_acceptance_report().accepted == True`; U9/V1 unchanged
  (primary view = prior behaviour). Q-4B-5 and Q-4B-6 now realized by the LR family.
- **Frozen invariants preserved:** oracle/labeling ↛ agents; leakage guard untouched
  (LR fits via the same leakage-safe assembled matrix); TauConfig placeholder,
  `calibrated=False`, synthetic δ≈0.
- **Awaiting ratification:** the LR harness (OD-1_harness.md) + Q-OD-1 interpretations
  (per-family metric, one-determinate edge case). Not tagged.

---

## Checkpoint 8 — Phase 5B: pilot plumbing (E1–E4, offline)

- **Timestamp:** 2026-06-29 (this session) · code + tests + docs; built to the
  oracle–agent join and **stopped** there (no live pilot, no analysis, no budget).
- **Completed modules (new `pilot/` package, measurement-side):**
  - `pilot/runner.py` (E1) — `run_pilot`: multi-instance × multi-level `{L0,L2,L3}`
    elicitation via an **injected** adapter; one immutable `ElicitationRecord` per
    `(instance, level)` (exact prompt + raw response verbatim); deterministic in
    `(suite, base_seed, levels, adapter)`. Reuses the frozen `RepresentationBuilder`,
    `enumerate_instances`, `SeedRegistry`, `RecordStore` — **no schema change**.
  - `pilot/elicitation.py` (E2) — single-shot decision pass + a separate `k`-draw
    **sampling pass**; both confidence signals captured (verbalized + self-consistency
    `Dispersion` = agreement fraction + normalized entropy); `SupportsSampling`
    protocol + `draw_samples` fallback; `UNPARSED` sentinel into the frozen
    `self_consistency_samples`. **No headline signal chosen** (Q9).
  - `pilot/join.py` (E3) — pure, read-only `join_evaluations`: joins
    `ElicitationRecord` + `OracleRecord` + `LabelRecord` by `instance_id`, under the
    **two OD-1 views kept separate** (primary tree-only; secondary {HistGB, LR}
    per-family + carried three-way determinacy) + the conflict-cell over-reliance flag
    (`a_prior` **read**, never recomputed). Imports record *types* from
    `common.schemas` only — **never** the `oracle`/`labeling` packages.
  - `pilot/metrics.py` (E4) — pure calculators: accuracy-by-level (per cell + pooled;
    primary view, secondary per family), over-reliance rate (+ by level),
    confidence-vs-determinacy table (both signals), three-way determinacy
    distribution. **No thresholds, no verdicts.**
  - `pilot/testing.py` — `StubAdapter` (offline, deterministic; scriptable `decide`
    + seeded/sequenced `sample`; parses real raw JSON so raw output is verbatim).
- **Commit-ready summary:** The pilot measurement path is plumbed end-to-end offline
  and stops at the oracle–agent join. The elicitation path never imports the truth
  side; the E3 join meets truth + measurement only as immutable data (records),
  preserving the bidirectional independence invariant.
- **Tests:** +33 (`tests/pilot/`: elicitation 12, runner 6, join 6, metrics 8;
  + independence guard `test_pilot_does_not_import_truth_side`). **330 passed, 1
  skipped** (the Phase 5A live test skips without a key). Determinism, dispersion-on-
  stub exact values, E3 known-answer joins, and E4 exact-value metrics all covered.
- **Independence guard:** ✅ bidirectional — truth ↛ agents, agents ↛ truth, **and
  pilot ↛ oracle/labeling** (new test). Leakage tests untouched + green.
- **Invariants preserved:** frozen `common/`, `datasets/`, `instances/`,
  `representation/`, `oracle/`, `labeling/` **unchanged**; `ElicitationRecord` reused
  (no schema edit); `TauConfig` placeholder, `calibrated=False`, synthetic δ≈0 — no τ
  values set.
- **Live run is GATED** on **Q-PILOT-1** (advisor ratification of Pilot Spec §6–§8
  thresholds), **Q-PILOT-2** (deliberate frontier-model pin; H2 needs the Q8
  open-weight lineages), and **Q-PILOT-3** (sample size `N`/`K` + budget per §4).
- **Not built (out of scope):** no live API calls / no pilot run / no budget spend;
  no statistics module (Q12, post-pilot — N14); no φ predictor (Q13 — N15); no τ
  calibration; no interpretation. Committed; **not tagged**.

---

## Checkpoint 9 — Pilot approval documents (Q-PILOT-1, Q-PILOT-3 drafts)

- Date: 2026-06-30
- Added: Pilot_Ratification_Packet_v1.md (advisor approval; §5–§7 thresholds, §11 signature block),
  Pilot_Budget_Specification_v1.md (sizing + transparent cost model + hard cap, [VERIFY] fields).
- Status: documents drafted from the frozen Pilot Study Specification v1; NO research decision changed.
  Q-PILOT-1 resolves on advisor signature; Q-PILOT-3 resolves on lead confirmation of [VERIFY] fields + cap.
  Q-PILOT-2 (model pin) still open. Live pilot remains gated. Repo unchanged in src/; docs only.
- Verification: docs-only; ruff/format/pytest unaffected (no code touched).

---

## Checkpoint 10 — End-to-end offline integration + project status (no new gates crossed)

- Date: 2026-06-30
- What: proved the **full truth + measurement pipeline runs end to end offline** — REAL
  `ScoringOracle` (OD-1 two views) + REAL synthetic labeler + offline `StubAdapter`
  elicitations via `run_pilot` → E3 `join_evaluations` over **real** records → E4
  descriptive metrics. This is the first exercise of the join on real `OracleRecord`s
  (prior tests used hand-built fixtures).
- Added (tests): `tests/pilot/test_integration_end_to_end.py` (6 tests, module-scoped
  oracle run ~76 s) — asserts the join links all 3 cells × {L0,L2,L3}, the REAL
  determinacy distribution `{globally_determinate:1, model_dependent:2, indeterminate:0}`,
  the OD-1 family pair, the PD cell's globally-determinate verdict, and the conflict
  cell's over-reliance machinery.
- Added (docs): `Pilot_Dry_Run_Report_v1.md` (offline rehearsal; stub agent — **not a
  finding**), `PROJECT_STATUS.md` (phase status + Q-PILOT-1/2/3 gate checklist + live-run
  recipe), and `PROJECT_INDEX.md` rows for both.
- Status: **336 passed, 1 skipped**; ruff/format clean. No frozen module, schema,
  `.env`, or `pyproject.toml` changed. No live API call, no budget, no hypothesis tested.
  The live pilot remains gated on Q-PILOT-1 (advisor signature), Q-PILOT-2 (model pin),
  Q-PILOT-3 ([VERIFY] + cap). Phase 6 (predictor/confirmatory) stays post-pilot.

---

## Checkpoint 11 — Experiment engine (Phase 5 G1) + gate guard + results serializer

- Date: 2026-07-01
- What: built the **neutral convergence coordinator** that runs the truth side (oracle +
  labeler) and the measurement side (agent elicitation) **independently** and joins their
  records — the experiment driver, sitting outside the independence guard's protected
  packages (it never wires one side into the other).
- Added (src):
  - `evaluation/engine.py` — `run_offline_rehearsal` (deterministic, offline, gate-free)
    and `run_pilot_session` (same flow, **gated**). `PilotAuthorization` (Q-PILOT-1/2/3
    clearance; all-unmet by default) + `require_authorization`/`PilotGateError`: the
    live entrypoint **refuses** to run — before any elicitation, spending nothing —
    unless all three gates are asserted cleared (mirrors the Phase 4A refusing skeleton).
    `PilotResult` bundles the joined evals + a JSON-able summary.
  - `pilot/report.py` — `summarize(joined)`: flattens the E4 metrics to a stable JSON-able
    dict (measurement-side, guard-safe; imports only `pilot.metrics`).
- Added (tests): `tests/evaluation/test_engine.py` (8: 4 fast gate-guard + 4 slow offline
  rehearsal on the real oracle) and `tests/pilot/test_report.py` (2). Superseded and
  removed `tests/pilot/test_integration_end_to_end.py` (its coverage now runs through the
  engine's offline rehearsal — one slow oracle run, not two).
- Status: **340 passed, 1 skipped**; ruff/format clean; independence guard still green
  (`pilot`/`agents` ↛ truth; the engine lives in the neutral `evaluation/` package). No
  frozen module, schema, `.env`, or `pyproject.toml` changed. **Still gate-free:** the
  live pilot cannot run without an explicit `PilotAuthorization` clearing Q-PILOT-1/2/3.

---

## Checkpoint 12 — LIVE PILOT EXECUTED (authorized 2026-07-02)

- Date: 2026-07-02 · **Authorization:** Pilot_Ratification_Packet_v2 §12 signed by the
  Lead Investigator (Q-PILOT-1); model pinned `gpt-4o-mini-2024-07-18`, fallback
  `gpt-4o-mini` (Q-PILOT-2); hard cap USD $3.00, K = 2 (Q-PILOT-3).
- Code added for the authorized run (offline-tested before execution): OpenAI adapter
  usage log + A-PILOT-1 sampling pass (temperature 1, `n=k`, seeded); runner/engine
  K-repetition support (prompts identical across repetitions); `evaluation/budget.py`
  hard-cap `BudgetGuardedAdapter` + `CostModel`; `evaluation/live_run.py` (plan
  estimate from the actual implementation, leakage pre-flight, model probe with
  authorized fallback, gated execution, stop-condition validation, SHA-256 manifest).
- **Execution:** model **`gpt-4o-mini-2024-07-18`** (no fallback needed); 36 chat
  completions (18 decision @ temp 0 + 18 sampling @ temp 1, k=5); 108/108 outputs
  parsed (100 %); 18/18 oracle–agent joins with both OD-1 views; prompts identical
  across K=2 and byte-reproduced by offline replay; leakage pre-flight PASSED;
  **actual cost $0.016672** of the $3.00 cap (remaining $2.983328). All authorized
  stop conditions evaluated — none triggered.
- **Results (exploratory; no significance claimed):** decision-pass variance across
  K=2 was **zero** (9/9 identical decisions, confidence Δ=0). DC-conflict cell:
  over-reliance on the wrong prior at **L0 and L3** (2/2 each, conf 0.90, unanimous
  self-consistency) but **not at L2** (one_hot, 2/2) — H1 direction visible under the
  OD-1 **secondary (LR) view** only; **OD-1 D4 fails on this suite** (trap not
  tree-realizable, as Q-4B-6 anticipated) → per pre-committed §7, **H3 narrows to
  model-class-specific** pending a tree-robust trap in the confirmatory suite. H4
  direction: neither confidence signal flagged insufficiency (wrong decisions carried
  *higher* verbalized confidence than the correct one). Full detail:
  `docs/Pilot_Report_v1.md`; artifacts: `runs/pilot_live_2026-07-02/` (gitignored,
  SHA-256 manifest).
- **Stopped after the pilot** per authorization: no confirmatory study, no Phase 6,
  no τ values set (`TauConfig` still placeholder), H2 untouched. Awaiting Lead
  Investigator review.

---

## Checkpoint 13 — Pilot review verdict (REFINE) + Confirmatory Study Design v1 (design only)

- Date: 2026-07-02 · **Review:** the Lead Investigator reviewed `Pilot_Report_v1.md`
  against the pre-committed §5–§7 criteria: **REFINE** — pilot accepted as a
  feasibility success; H3-narrowing accepted as the pre-committed §7 outcome; H4
  direction + L0 digestibility carried as hypotheses; H2 stays out of scope.
- Built (design only; **zero API calls, zero spend**):
  - `confirmatory/suite.py` — six seeded cell families (PD control, DC-agree canonical
    control, DC-agree **neutral-prior** evidence-necessity cell, DC-conflict
    **informative-missingness** trap, DC-conflict **datetime** trap, DC-conflict
    encoding at pilot-verified K=8). Parameters fixed a priori (D5; one disclosed
    iteration: K=40 encoding rejected for failing round-trip integrity).
  - `confirmatory/d4_check.py` — offline OD-1 **D4 verification** on the real oracle.
    **Result: D4 SATISFIED** — missingness and datetime traps realized under the
    tree-only primary view in 2/2 replicates each (default config); artifacts in
    `runs/confirmatory_design_v1/` (incl. the rejected K=40 attempt).
  - `evaluation/confirmatory_plan.py` — sizing + measured-token cost estimate
    (0.5578 tokens/char pilot calibration): 144 instances, 1,728 calls, ≈ $0.79;
    proposed hard cap $5.00.
  - `docs/decisions/Confirmatory_Study_Design_v1.md` — the ratification packet
    (suite, D4 results, digestibility contrasts, sizing/sampling, budget envelope,
    **pre-registered analysis plan**, τ proposal, integrity, §13 authorization block).
- Tests: +35 (suite 15, d4_check 4, plan 3, + guard extension: `confirmatory` is
  truth-side — never imports `agents`/`pilot`). Independence guard green (now
  3 truth packages × forbidden {agents, pilot}).
- **Gate:** everything now waits on **Q-CONF-1** (§13 signature). No live run, no
  analysis module, no Phase 6 until then. Frozen modules, pilot artifacts, and
  `Pilot_Report_v1.md` untouched.

---

## Checkpoint 14 — CONFIRMATORY STUDY EXECUTED (ratified §13, 2026-07-03)

- Date: 2026-07-03 · **Ratification:** §13 signed (design as written; cap $5.00;
  model `gpt-4o-mini-2024-07-18`; τ ratified — `TauConfig.calibrated=True` for the
  synthetic arm in its own reviewed commit; H3 branch acknowledged). Q-CONF-1 RESOLVED.
- Built (committed before any live call): `stats/confirmatory.py` — the §9
  pre-registered analysis (E1/E2 paired exact McNemar, E3 unpenalized logistic Wald
  slopes for both confidence signals, Holm, digestibility + stratified sensitivity;
  all aggregation rules fixed pre-data; one documented deviation: statsmodels not in
  the approved deps → stratified breakdown stands in for the mixed-effects
  sensitivity). `evaluation/confirmatory_run.py` — the ratified live routine
  (incremental persistence, transient-only retry with backoff, $5.00 per-call cap,
  stop conditions with persist-and-halt, full offline prompt replay validation).
- **Execution:** 144 instances × {L0,L2,L3} × K=2 + k=10 sampling =
  **1,728 API calls exactly as planned**; `gpt-4o-mini-2024-07-18` (no fallback);
  **9,504/9,504 outputs parsed (100 %)**; 864/864 joins; byte-exact reproducibility
  (K-repetition + full offline replay); leakage pre-flight PASSED; 0 retries;
  **actual cost $0.718867** of the $5.00 cap. All ratified stop conditions passed.
- **§9 results (applied once):** E1 (H1, primary view, trap families) **NULL**
  (floor/ceiling mechanics — datetime never uses the evidence at any level;
  missingness agent-prior mean/median is tree-acceptable). E2 (H3, planted a_prior
  adoption) **NULL** (zero discordance; the agent never adopts `drop_rows` and always
  adopts `categorical`). **E3 (H4) REJECTED the null decisively** — verbalized-
  confidence slope −53.97 (p < 1e-15, n=720), dispersion slope −15.05 (p = 3e-8):
  both signals **anti-correlate** with correctness. **Narrowed H3 replicated at
  scale** (encoding/LR view: over-reliance L3 1.000 vs L2 0.083, RD +0.917,
  p = 4.8e-7). Exploratory (labeled): the neutral-prior cell shows the cleanest
  evidence-use gradient (log-share 92 % → 54 % → 0 % across L0→L2→L3).
  Full report: `docs/Confirmatory_Report_v1.md`.
- New open question: **Q-CONF-2** (agent-empirical vs schema-classical `a_prior` —
  construct alignment vs D5 trap-tuning; gates any Phase 6 H3 redesign).
- **STOPPED after the report** per ratification: Phase 6 not begun; recommendations
  not acted on. Awaiting Lead Investigator review.

---

## Checkpoint 15 — Confirmatory results ACCEPTED; OD-1 A1 recorded; Phase 6 Design v1 drafted

- Date: 2026-07-03 · **Review verdict:** results **ACCEPTED as final** for the
  confirmatory round — E1/E2 nulls accepted and reported in full (no reanalysis, no
  methodology change); E3 (H4) and the narrowed H3 replication accepted as the
  round's positive findings; the neutral-prior gradient stays exploratory until
  replicated under pre-registration.
- **Q-CONF-2 RESOLVED — OD-1 Amendment A1 (D5)** recorded in the decisions log:
  prior-elicitation-based conflict construction permitted, subject to (1) measure
  once + freeze, (2) no agent-informed iteration afterward, (3) claim reworded to
  *over-reliance on the agent's own prior*, (4) this round's nulls reported alongside
  any Phase 6 result.
- Drafted (design only; **zero live spend**): `docs/decisions/Phase6_Design_v1.md` —
  (a) the A1 prior-elicitation protocol with its own budget (10 fixed contexts,
  40 calls, ≈ $0.004, proposed cap $0.25) gated on a **separate** §B sign-off
  (Q-P6-2); (b) own-prior conflict-cell construction rules with oracle-only
  verification and N20 endpoint-visibility placement; (c) the pre-registered E1′
  neutral-gradient endpoint (fresh data; this round's 92/54/0 as sizing hypothesis
  only); (d) the datetime floor recorded as a standing digestibility finding with
  follow-ups requiring their own pre-registration; (e) the path-to-paper mapping
  (C1 framework, C2 H4 confirmed, C3 narrowed H3 replicated, C4 honest nulls +
  A1 methodology, C5 labeled exploratory signals).
- **Gate:** Q-P6-1 (§A design ratification) and Q-P6-2 (§B elicitation sign-off).
  No live run, no Phase 6 build, no paper drafting until signed. Frozen modules,
  pilot/confirmatory artifacts, and both reports untouched (docs-only checkpoint).

---

## Checkpoint 16 — Phase 6 Design v1.1 ratified (§A with modifications) + elicitation authorized (§B); handoff phases B/A/D

- Date: 2026-07-03 (signatures) / 2026-07-05 (recorded) · docs + repo-hygiene only.
- **§A signed (ratify with modifications):** packet bumped to **v1.1** — (1) the
  two-condition stability rule (K=3 temp-0 unanimity AND k=10 mode ≥ 8/10; frozen,
  no post-hoc adjustment); (2) standby contexts P11–P13 declared now (elicited only
  if a decision type lacks a stable prior; "standby-invoked" flag; same rule). All
  other sections ratified as written, incl. the §6 C1–C5 path-to-paper mapping.
- **§B signed (Authorize):** prior elicitation under the modified §2 — ≈ $0.004
  (≤ ≈ $0.005 with standby), **hard cap $0.25**, pin `gpt-4o-mini-2024-07-18`
  (fallback recorded). **Q-P6-1 + Q-P6-2 RESOLVED.** The elicitation **runner
  build/run is a separate, later authorization** (after repo hygiene).
- **Handoff work (Staff-engineer audit phases):** MIT `LICENSE` added; `README.md`
  rewritten for the current project state (results linked, not summarized);
  python 3.13 added to the CI matrix; repository pushed to the private GitHub
  remote `HXRIkumar/aura-research` with all history and tags incl.
  `v0.8-confirmatory-complete`; the accidentally-emptied
  `Pilot_Ratification_Packet_v1.md` working-tree change restored to the committed
  version. Hygiene phase (runner/ removal, session-report archiving, scaffold
  pruning, doc renames, pre-commit bump) follows as its own commits.
