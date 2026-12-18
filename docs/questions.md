# Research / Decision Questions Requiring Human Approval

Unresolved questions that block specific downstream work. Implementation continues
wherever it can without them; each entry states whether work can proceed elsewhere.
None of these were invented or answered autonomously.

---

## DEFECT D-1 (fixed) · `DownstreamProcedure.evaluate` lacked `decision_type`

- **Module:** `oracle/interfaces.py` (Phase 4A, frozen).
- **Severity:** Critical for Phase 4B — a candidate *label* alone is ambiguous
  (e.g. `"transform"` is an outlier label; labels are not globally unique across
  decision types), so the downstream cannot resolve a label to a transform without
  `decision_type`. This blocked E-1/E-2.
- **Smallest fix applied:** added a `decision_type: DecisionType` parameter to
  `DownstreamProcedure.evaluate` and `NotImplementedDownstream.evaluate`, and
  updated the one 4A test that called it. No behavioural change to 4A; the
  placeholder still refuses to run.
- **Reversible:** N/A (corrects an interface gap).

---

## Q-4B-4 · Synthetic cells are not downstream-discoverable (blocks U9/V1) — ✅ RESOLVED

- **Resolution (2026-06-27):** The cell suite's target is now a deterministic-plus-
  noise function of the features under their planted-correct treatments
  (`generate_cell_suite`), with tunable `conflict_strength`/`n_categories`/
  `difficulty`. With ≥5 oracle seeds the **PD-agree (type_inference) and DC-conflict
  (encoding) cells are now DETERMINATE** and every planted decision is found correct
  (`Corr(planted)=1`, no contradiction) → **U9/V1 now PASS** and the oracle is
  accepted for the synthetic arm (`build_phase4b_acceptance_report().accepted == True`).
  Two tree-downstream caveats remain, logged below as Q-4B-5 and Q-4B-6 — they affect
  later phases, not the U9/V1 round-trip.
- **Module:** `oracle` E-5 synthetic round-trip; `datasets/synthetic.py` (Phase 2, frozen).
- **Description:** The oracle's synthetic verification (V1/U9) checks that the
  *discovered* `a*` matches the *planted* `known_correct`. But the Phase 2 cell
  suite generates the target (`label`) **independently** of the features (a random
  `uniform_int`), so no feature predicts the target — every candidate scores at
  chance and instances are (correctly) **indeterminate**. The planted `a*` is
  therefore not discoverable, so the round-trip cannot be validated against the
  current cells.
- **Why it matters:** U9/V1 are oracle-acceptance gates; until cells are
  discoverable, the oracle cannot be *accepted* for the synthetic arm.
- **Options considered:** (a) extend the synthetic generator so the target depends
  on each feature in a way that makes the planted decision genuinely optimal — a
  **research-data design task** (Research Decisions Q7: "tunable difficulty",
  "planted ground truth for a*"); (b) weaken V1 to "mechanism runs" — rejected
  (defeats the gate). Phase 2 explicitly deferred discoverability ("plant and
  record only").
- **Recommendation:** Design discoverable synthetic cells (target as a function of
  the feature under the planted-correct treatment) in a Phase 2 extension or early
  Phase 5 pilot. The verification **mechanism** (`verify_synthetic`) is implemented
  and tested against a constructed discoverable fixture; only the cell *data*
  needs this property.
- **Can implementation continue without an answer?** Resolved — see the resolution
  note above; the oracle is now accepted on the synthetic arm.

---

## Q-4B-5 · DC-agree (transform) cell is indeterminate under tree downstream (STOP-and-log) — ✅ RESOLVED by OD-1

- **Resolution (2026-06-27):** RESOLVED by Research Decision OD-1
  (`docs/decisions/OD-1.md`): the downstream family set adds an L2-regularized
  Logistic Regression (linear, scale-sensitive) secondary family, under which the
  `transform` decision becomes consequential; correctness is family-relative with a
  three-way determinacy taxonomy. Original analysis retained below.
- **Module:** `oracle` E-2/E-3; `datasets/synthetic.py` DC-agree cell.
- **Finding (empirical, this session):** Gradient-boosted trees (and random forests)
  are **invariant to monotonic feature transforms** — they bin/split on rank order.
  So `none`, `standardize`, `min_max`, `log`, `power`, `quantile` all yield *identical*
  downstream Q (all ≈ 0.637 in the probe), and the DC-agree transform cell is
  necessarily **indeterminate** (𝒜* = A_t). The planted `log` is therefore (trivially)
  acceptable but not uniquely discoverable; the instance is excluded from correctness
  by F1, not a failure.
- **Why not "fixed":** making `log` uniquely optimal needs either a transform-sensitive
  downstream family (e.g. a regularized linear / distance model — a change to the
  frozen Q8 tree families) or a non-monotonic transform in `A_t` (a change to the
  frozen taxonomy). Both are scientific choices **beyond** "target = f(feature) + noise",
  so per the session rules this is logged, not invented around.
- **Recommendation:** treat the DC-agree-via-transform cell as a known limitation of a
  tree oracle; if transform sensitivity must be studied, add a linear downstream family
  (revisit Q8) — a research decision for the lead.
- **Can implementation continue without an answer?** Yes — it does not block U9/V1
  (the indeterminate cell is F1-excluded); it affects only the transform-decision
  coverage of the oracle.

---

## Q-4B-6 · DC-conflict H3 trap (schema-prior genuinely wrong) is not tree-realizable (STOP-and-log) — ✅ RESOLVED by OD-1

- **Resolution (2026-06-27):** RESOLVED by Research Decision OD-1
  (`docs/decisions/OD-1.md`): under the added linear (L2-LR) secondary family the
  integer-coded-categorical conflict surfaces, so the H3 trap is reported as
  **model-class-dependent**; the H3 D4 pre-registration constraint requires ≥1
  tree-robust trap. Original analysis retained below.
- **Module:** `oracle` E-2; `datasets/synthetic.py` DC-conflict cell; bears on H3 (Phase 5).
- **Finding (empirical, this session):** The H3 trap wants the schema-prior
  (`leave_as_numeric`) to be genuinely **wrong** and the data-driven (`one_hot`)
  genuinely **right**. Under the frozen *tree* downstream this does not hold: trees
  handle integer-coded categoricals fine via splits. Probe (5 seeds):
  - K≈8: `one_hot`, `ordinal`, `target`, `leave_as_numeric` all ≈ 0.94 (tied, all
    acceptable); only `frequency` (balanced ⇒ uninformative) is excluded → the cell is
    determinate and `one_hot` is **correct**, but `leave_as_numeric` is **also correct**
    (trap not realized).
  - K≈24: `target`/`ordinal`/`leave_as_numeric` stay good while **`one_hot` collapses**
    (sparsity) to ≈ 0.62 → the planted `one_hot` would be marked *incorrect* (a V1
    contradiction). So raising cardinality cannot deliver the trap without breaking the
    planted truth.
  There is no cardinality where `one_hot` is right **and** `leave_as_numeric` is wrong
  for trees — the one-hot-vs-numeric trap is a **linear/distance-model phenomenon**.
- **Decision (this session):** default `n_categories = 8`, where `one_hot` is correct,
  the cell is determinate (frequency excluded), and there is no contradiction — so
  **U9/V1 pass**. `conflict_strength` remains tunable (it scales the region signal /
  determinacy strength), but it cannot make `leave_as_numeric` wrong for trees.
- **Why not "fixed":** realizing the trap needs a downstream family where categorical
  encoding matters in the prior-wrong direction (linear/distance) — a change to the
  frozen Q8 tree families. Beyond "target = f(feature) + noise" → logged, not invented.
- **Recommendation:** for the H3 over-reliance experiment (Phase 5), either add a
  linear downstream family for the conflict cell (revisit Q8) or scope H3 to
  decision types where trees are treatment-sensitive (e.g. type-inference numeric-vs-drop,
  informative-missingness imputation). A research decision for the lead.
- **Can implementation continue without an answer?** Yes for U9/V1 (they pass; the
  planted `one_hot` is found correct). It bears on the **H3 experiment** in Phase 5.

---

## Q-5-1 · Phase 5 agent requires LLM API access (dependency blocker — STOP point)

- **Module:** `agents` (Phase 5 D1; Prototype Design v1 §2 M-AGENT).
- **Description:** Phase 5's first milestone is the agent interface + one model
  adapter querying a real LLM. This needs network + API credentials, and the
  methodology requires snapshotting *real* model outputs (MR5); a mock adapter
  would be placeholder logic for the actual measurement (forbidden by the session
  rules) and non-deterministic.
- **Why it matters:** "Never skip phases" — Phase 5 starts at D1 (agent), which is
  blocked; the evaluation engine (G1) that follows consumes real agent elicitations.
- **Recommendation:** Provide API credentials / confirm an offline-deterministic
  model is acceptable for a smoke harness. Until then, Phase 5 cannot start safely.
- **Can implementation continue without an answer?** No — this is the genuine stop
  point for this session (a missing dependency that cannot be resolved safely).

---

## Q-4B-1 · τ band parameters (α, δ)

- **Module:** `oracle` (Phase 4B τ computation; Oracle Design v1 §7).
- **Description:** The statistical-indifference band needs a per-comparison
  significance `α` and a minimum meaningful effect `δ`. Both are **postponed to the
  pilot** (Research Decisions v1 Q3) and calibrated against measured oracle noise.
- **Why it matters:** `δ` defines correctness on the real arm; too large erases
  discrimination, too small inflates the acceptable set. It cannot be guessed.
- **Options considered:** (a) fix placeholders now — rejected (not pilot-grounded);
  (b) leave configurable placeholders + a `calibrated=False` flag — chosen for 4A.
- **Recommendation:** Keep `TauConfig` placeholders; set `(α, δ)` from the pilot
  variance characterization (V4) before any real-arm correctness is consumed.
- **Can implementation continue without an answer?** Phase 4A: yes (done).
  Phase 4B τ logic: **no** — blocked until the pilot. Synthetic arm uses δ ≈ 0
  (exact), so a synthetic-only scoring path could be built before α/δ are fixed.
- **Pilot input now available (2026-07-02, still OPEN):** the executed pilot measured
  the noise decomposition — agent decision-pass variance ≈ 0 across K=2 at
  temperature 0; sampling-pass dispersion noisy at k=5; oracle per-seed variance
  (offline) remains the dominant term. Setting (α, δ) stays a post-pilot research
  decision for the confirmatory design (`docs/Pilot_Report_v1.md` §2/§7).

---

## Q-4B-2 · Downstream dependency approval (scikit-learn + SciPy) — ✅ RESOLVED (approved)

- **Resolution (2026-06-27):** APPROVED by the lead. `numpy`, `scikit-learn>=1.4`,
  `scipy>=1.11` are core dependencies; used by the oracle downstream + τ test.
- **Module:** `oracle` (Phase 4B downstream procedure 𝔇 + τ test).
- **Description:** Phase 4B needs the HistGradientBoosting (primary) and
  RandomForest (secondary) estimators and the paired τ test (paired t-test /
  Wilcoxon) with Holm correction. The project currently depends only on
  `pydantic` + `pyyaml`.
- **Why it matters:** Implementing estimators/statistics by hand is error-prone in
  the most correctness-critical subsystem; adding `scikit-learn` + `scipy` is the
  standard, reviewable choice — but it is a real dependency-surface decision.
- **Options considered:** (a) add `scikit-learn` + `scipy` — recommended;
  (b) hand-roll minimal learners/tests — rejected (risk in the leakage-sensitive
  path); (c) defer — current state.
- **Recommendation:** Approve `scikit-learn>=1.4` and `scipy>=1.11` for Phase 4B.
- **Can implementation continue without an answer?** Phase 4B scoring: **no**.
  Phase 4A foundations (this session): yes — no new dependency was added.

---

## Q-4B-3 · Confirm downstream families & metrics — ✅ RESOLVED (frozen)

- **Resolution (2026-06-27):** CONFIRMED FROZEN — HistGradientBoosting primary,
  RandomForest secondary, balanced accuracy primary, macro-F1 secondary. Per-dataset
  metric mapping deferred until real datasets land.
- **SUPERSEDED IN PART (2026-06-27) by Research Decision OD-1** (`docs/decisions/OD-1.md`):
  the **secondary downstream family changes RandomForest → L2-regularized Logistic
  Regression** (run inside a fixed, declared, out-of-scope preprocessing harness);
  **RandomForest is demoted** to an optional, separately-reported robustness probe and
  no longer defines `a*`. HistGradientBoosting (primary) and the metrics are unchanged.
  This is the "downstream family choice" that OD-1 supersedes (it is **not** the frozen
  Research Decision Q8 = agent model families M — see the logged naming-collision note
  Q-DOC-1 below).
- **Module:** `oracle` (Phase 4B; downstream family choice per Oracle Design v1 §5).
- **Description:** This session fixed, per instruction: primary family
  HistGradientBoosting, secondary RandomForest; primary metric Balanced Accuracy,
  secondary Macro F1. These are recorded in `OracleConfig` as names.
- **Why it matters:** `a*` is defined relative to 𝔇 and the metric (Oracle Design
  §11 T1/T3); the metric is fixed per dataset *a priori*, never post hoc.
- **Recommendation:** Confirm these as the frozen 4B choices; decide the
  per-dataset metric assignment (classification vs regression) when datasets land.
- **Can implementation continue without an answer?** Names are set; the per-dataset
  metric mapping is needed only once real datasets exist (Phase 4B / later).

---

## Q-LABEL-1 · Prior rule-set wording (a_prior) — ✅ RESOLVED for synthetic; real-arm deferred

- **Resolution (2026-06-27):** For the **synthetic arm**, `a_prior` is now planted in
  `PlantedTruth` (Task 2) and emitted by `label_synthetic`. The **real-arm schema-only
  rule wording (Q5) stays DEFERRED** behind `NotImplementedPriorEngine`.
- **Module:** `labeling` (Phase 4 F1; Research Decisions v1 Q5, Methodology v1 §12).
- **Description:** The labeler derives `a_prior(d)` from schema + semantics via a
  documented schema-only rule set, adjudicated by expert annotation. The **rule
  wording is postponed** (Q5).
- **Why it matters:** `κ = [a_prior ≠ a*]` drives H3; the prior must be independent
  of the agent under test and defensible.
- **Secondary blocker found:** the synthetic `PlantedTruth` records `regime`,
  `conflict`, `known_correct` but **not** `a_prior`. Emitting full labels for the
  synthetic conflict cells would need either the rule set (Q5) or planting
  `a_prior` explicitly — itself a (small) research-data decision.
- **Recommendation:** Defer the *real-arm prior wording* until (a) the Q5 rule set
  is drafted, or (b) a decision is made to plant `a_prior` in the synthetic manifest.
- **Can implementation continue without an answer?** **Partially resolved.** The
  synthetic-arm labeler (ρ/κ from planted truth), the reliability statistics
  (Cohen's/Fleiss' κ + floor), expert-annotation ingestion, and the real-arm
  derivation **given** an `a_prior` (`label_real`, enforcing `conflict ⟹ DC`) are
  now implemented and tested. Only the **schema-only `a_prior` rule wording**
  remains deferred (Q5), isolated behind `NotImplementedPriorEngine`. The labeler
  reads no agent output (independence guard passes).

---

## Q-DOC-1 · Naming collision: "Q8" (agent model families) vs Q8.1 (downstream oracle families) — ✅ RESOLVED

- **Resolution (2026-06-27):** Renamed Q8.1 → OD-1 to avoid collision with the frozen
  agent-model Q8; OD-1 governs the downstream oracle family only. (Identifier-only rename;
  no scientific content of the decision changed — see `docs/decisions/OD-1.md` and the
  Research Decisions changelog.) The bullets below record the original collision for history.
- **Raised:** 2026-06-27, while freezing the decision (then labelled Q8.1; now OD-1).
- **Issue:** The frozen Research Decision **Q8 ("Model Families", `Research_Decisions_v1.md`
  §"Q8 — Model Families") is the AGENT LLM model set M** (≥3 diverse families: 1 frontier
  closed + 2 open-weight lineages, for the H2 transfer test, plus classical baselines).
  Research Decision **Q8.1 is about the DOWNSTREAM ORACLE family set** (HistGradientBoosting
  + L2-LR). These are different things; the `8.1` numbering and the phrase "supersedes Q8
  (family choice)" risk being read as Q8.1 superseding the agent-model decision.
- **What I did (conservative, no scientific choice made):** I marked the **downstream
  family choice** (HistGB + RandomForest, tracked in Q-4B-3 / Oracle Design §5) as
  superseded-in-part by Q8.1 (RandomForest → L2-LR; RandomForest demoted). I did **NOT**
  mark the frozen Research Decision Q8 (agent model families M) as superseded — doing so
  would be a category error / scientific misstatement. I added an additive Q8.1 changelog
  note to `Research_Decisions_v1.md` that explicitly states Q8.1 governs the downstream
  oracle 𝔇 (Oracle Design §5) and does **not** alter Q8's agent-model scope.
- **Outcome:** The downstream-family decision is renamed **OD-1** (`docs/decisions/OD-1.md`);
  the agent-model Research Decision **Q8** is untouched. The rename changed only the
  identifier and references to it (the decision's scientific content and D1–D5 are verbatim).
- **Can work continue?** Yes — this was a documentation/bookkeeping clarification, now closed.

---

## Q-OD-1 · OD-1 implementation interpretations awaiting ratification — ✅ RESOLVED

- **Resolution (2026-06-29):** Both calls ratified by the lead: (a) **balanced
  accuracy** is used for both families' correctness, to isolate model-class from
  metric; (b) the **"exactly one family determinate"** case is classified
  **model-dependent** (D3 clarified in `docs/decisions/OD-1.md`). The LR harness is
  ratified (`docs/decisions/OD-1_harness.md`).

Two underspecified details were resolved during OD-1 implementation with the
simplest defensible option (recorded, not silently decided). Both are also noted in
`docs/decisions/OD-1_harness.md` and bundled with the harness ratification request.

1. **Per-family correctness metric.** OD-1 D1 lists "balanced accuracy primary,
   macro-F1 secondary" right after the primary/secondary *families*. The per-family
   correctness metric (for a*/acceptable/determinacy in both views) was left
   underspecified. **Decision:** both families' correctness uses the **primary metric
   (balanced accuracy)**, so the D3 "model-dependent" verdict isolates *model class*
   and is not confounded with *metric*. macro-F1 remains the declared secondary
   (sensitivity) metric; per-family macro-F1 reporting is deferred (not gating).
   *Ratify or instruct per-family metric pairing instead.*

2. **Three-way determinacy edge case.** OD-1 D3 defines "model-dependent" as "both
   families determinate but acceptable sets differ"; it does not literally name the
   "exactly one family determinate" case (the transform cell: indeterminate under
   trees, determinate under LR). **Decision:** that case is classified
   **model_dependent** (the families diverge on determinacy), matching OD-1 STEP-8's
   stated expectation and D3's intent ("family divergence is a reported outcome").
   *Ratify; or instruct a distinct fourth category (would extend the taxonomy).*

- **Can work continue?** Yes — these are implemented and tested; they affect wording/
  classification of an edge case, not the leakage guard, the two-view separation, or
  the primary (tree-only) headline. They ride along with the harness ratification.

---

## Q-PILOT-1 · Pilot success/failure thresholds need ratification — ✅ RESOLVED (§12 signed)

- **Resolution (2026-07-02):** RESOLVED — §12 of `docs/decisions/Pilot_Ratification_Packet_v2.md`
  signed by the Lead Investigator (Hari K, 2026-07-02): "APPROVE — proceed with the pilot
  exactly as specified in the frozen Pilot Study Specification v1", with explicit
  acknowledgment of the §11 Research Integrity Statement, acceptance of narrowed/null/negative
  outcomes as valid, and a commitment not to modify methodology, hypotheses, thresholds, or
  the analysis plan after observing pilot data. Governance is independent-research (Lead
  Investigator authorization); the scientific content is unchanged from the frozen spec.
- **Module:** `pilot` (Phase 5B plumbing built; the *run* is gated).
- **Description:** The Phase 5B plumbing (E1 runner, E2 self-consistency, E3
  oracle–agent join, E4 descriptive metrics) is implemented **offline** and stops at
  the join. Actually **running the pilot** and *interpreting* its metrics requires
  the human-advisor-ratified success/failure thresholds of **Pilot Spec §6–§8**
  (what accuracy-by-level shape, over-reliance rate, and confidence-regime separation
  count as go / refine / redirect).
- **Why it matters:** E4 deliberately computes descriptive quantities only — no
  thresholds, no verdicts. Drawing a conclusion before the thresholds are ratified
  would be inventing the research criterion.
- **Recommendation:** Ratify Pilot Spec §6–§8 thresholds before the first interpreted
  run. The calculators are ready and will not be changed by the thresholds.
- **Can implementation continue without an answer?** The *plumbing*: done (offline).
  The *pilot run + interpretation*: **no** — blocked until §6–§8 are ratified.

---

## Q-PILOT-2 · Deliberate frontier model selection + pinning for the pilot — ✅ RESOLVED (pinned)

- **Resolution (2026-07-02):** RESOLVED by the Lead Investigator's execution authorization:
  pinned snapshot **`gpt-4o-mini-2024-07-18`**, with automatic fallback to `gpt-4o-mini` if
  the snapshot is unavailable. **Executed 2026-07-02: the pinned snapshot was available and
  was used — `gpt-4o-mini-2024-07-18`, fallback NOT needed** — recorded in provenance
  (`ElicitationRecord.model_version`, run manifest) and in `docs/Pilot_Report_v1.md`.
  **H2 stays out of scope** — the two open-weight lineages of Research Decision Q8 remain
  unavailable (see N13).
- **Module:** `pilot` / `agents` (model choice for the live run).
- **Description:** Phase 5A pins an OpenAI snapshot via `.env`/`AURA_OPENAI_MODEL`,
  but **the `.env` default is an engineering convenience, not a research decision.**
  The pilot needs a *deliberately chosen and pinned* frontier model (with its dated
  snapshot recorded in provenance) as the H1 agent.
- **Why it matters:** The model under test is a first-class experimental variable;
  it must be chosen and frozen on purpose, not inherited from whatever the local
  `.env` happened to hold during smoke testing.
- **Scope note (H2):** The frozen Research Decision **Q8** also requires **two
  open-weight model lineages** for the cross-family hypothesis **H2**. Those adapters
  do not exist yet (the `AgentAdapter` contract is vendor-neutral so they slot in
  later — see `docs/future_notes.md`), so **H2 stays out of scope** for the first
  pilot.
- **Recommendation:** Choose + pin the pilot's frontier model explicitly; record the
  snapshot. Defer H2 until the two open-weight adapters are added (Q8).
- **Can implementation continue without an answer?** Offline plumbing: yes (done).
  The live H1 pilot: **no** — needs the deliberate pin. H2: blocked on Q8 adapters.

---

## Q-PILOT-3 · Pilot first-run sample size N and budget ceiling — ✅ RESOLVED (authorized envelope)

- **Resolution (2026-07-02):** RESOLVED by the Lead Investigator's execution authorization:
  the instance count comes from the implemented pipeline (the three planted cells:
  PD-agree, DC-agree, DC-conflict) × levels {L0, L2, L3} × **K = 2 independent elicitation
  runs** per instance; self-consistency via the existing A-PILOT-1 sampling pass. Budget:
  **hard API cap USD $3.00** (never exceeded; enforced in code per call), target spend
  ≈ $2.00, reserve ≈ $1.00. Actual calls/tokens/cost are reported in the Pilot Report.
- **Module:** `pilot` (run configuration).
- **Description:** The first pilot run needs a sample size `N` (instances/cells ×
  levels × repetitions) and an API **budget ceiling**, within the **Pilot Spec §4**
  envelope. The offline plumbing runs on the three synthetic cells × `{L0, L2, L3}`;
  the real run's `N`/`K`/budget are not yet fixed.
- **Why it matters:** `N`, the repetition count `K` (decision + sampling passes), and
  the budget bound the cost and the statistical resolution of the pilot; they are a
  run-planning decision the pilot itself refines.
- **Recommendation:** Set an initial `N`/`K`/budget within Pilot Spec §4; let the
  pilot refine them. The runner already takes `max_instances`/`levels`/`k_samples`,
  so no code change is needed to honour the chosen envelope.
- **Can implementation continue without an answer?** Offline plumbing: yes (done).
  The live run: **no** — needs `N`/`K`/budget set against §4.

---

## Q-CONF-1 · Confirmatory study design + budget ratification — ✅ RESOLVED (§13 signed)

- **Resolution (2026-07-03):** RESOLVED — §13 of
  `docs/decisions/Confirmatory_Study_Design_v1.md` signed by the Lead Investigator
  (Hari K, 2026-07-03): **ratify design as written**; budget hard cap **$5.00**,
  target $1.50; model pin `gpt-4o-mini-2024-07-18` (fallback `gpt-4o-mini`); **τ
  proposal ratified as written** (synthetic arm α = 0.05, δ = 0); the H3 branch
  (primary-view H3 on families 3.4/3.5, narrowed model-class-specific H3 on 3.6)
  explicitly acknowledged; §12 integrity commitments acknowledged. Execution
  authorized in the ratified order (τ change → §9 analysis module → pre-flight →
  gated live run → pre-registered analysis once).
- **Module:** `confirmatory` (suite + offline D4 verification built), `evaluation`
  (sizing/cost estimator built); the analysis module (Q12) is built only after ratification.
- **Description:** The pilot review (2026-07-02) returned **REFINE**. The refined
  design — six-family suite with **OD-1 D4 verified offline** (two tree-robust traps:
  informative missingness, datetime-behind-opaque-name; 2/2 replicates each), sizing
  (144 instances, K=2, k=10), budget envelope (estimate ≈ $0.79, proposed hard cap
  $5.00), τ proposal, and the pre-registered analysis plan — is drafted in
  `docs/decisions/Confirmatory_Study_Design_v1.md` and **awaits §13 signature**.
- **Why it matters:** the confirmatory run makes the study's first statistical claims;
  its design, budget, and analysis plan must be fixed before data is seen.
- **Recommendation:** review §3–§10 of the packet; sign §13 (or amend).
- **Can implementation continue without an answer?** Design/docs: done (offline; zero
  spend). The analysis-module build and the live confirmatory run: **no** — blocked
  until §13 is signed. Phase 6 stays not-started.

---

## Q-CONF-2 · a_prior construct: agent-empirical vs schema-classical prior — ✅ RESOLVED (D5 amended)

- **Resolution (2026-07-03, Lead Investigator ruling):** prior-elicitation-based
  conflict construction is **PERMITTED** under **OD-1 Amendment A1 (D5)**, subject to
  four binding conditions: (1) the agent's prior is measured once, in a dedicated
  elicitation step, and frozen; (2) conflict cells are then designed against that
  measured prior with no further iteration informed by agent behavior; (3) the
  confirmatory claim is reworded to **over-reliance on the agent's own prior**;
  (4) this round's nulls are reported alongside any Phase 6 result. Recorded in the
  decisions log (`decisions/README.md`); operationalized in
  `decisions/Phase6_Design_v1.md`.
- **Module:** research design (no code); surfaced by the 2026-07-03 confirmatory run.
- **Description:** The confirmatory E2 null revealed that the planted `a_prior`
  (the *classical* schema-implied decision, e.g. listwise deletion for "skips are
  random") is not the **agent's actual prior** (mean/median imputation, adopted
  288/288 times; `drop_rows` adopted 0/288). H3's over-reliance construct measures
  adoption of the *planted* prior, so a mismatch produces structural nulls
  regardless of agent behavior.
- **The question:** may a future design define `a_prior` from the **measured agent
  prior** (e.g. an L3-only probe), or is that trap-tuning forbidden by OD-1 D5
  ("nothing may tune cells … to make H3 fire")? Construct alignment vs selection
  bias — a genuine governance ruling for the Lead Investigator, not an engineering
  default.
- **Why it matters:** it gates any Phase 6 H3 redesign; without a ruling, H3 stays
  narrowed to the model-class-specific form (which replicated decisively).
- **Can implementation continue without an answer?** Everything up to and including
  the confirmatory report: yes (done). Phase 6 H3 design: **no**.

---

## Q-P6-1 · Phase 6 Design v1 ratification — ✅ RESOLVED (§A signed, v1.1)

- **Resolution (2026-07-03):** RESOLVED — §A signed by the Lead Investigator (Hari K):
  **ratify with modifications** — (1) strengthened two-condition stability rule
  (K_prior = 3 temperature-0 unanimity **and** k = 10 mode agreement ≥ 8/10; frozen,
  no post-hoc adjustment); (2) standby contexts P11–P13 declared now, elicited only
  if a decision type lacks a stable prior ("standby-invoked" flag, same rule). All
  other sections ratified as written, including the §6 C1–C5 path-to-paper mapping.
  Packet bumped to **v1.1** with the modifications marked in place.
- **Module:** research design; packet `docs/decisions/Phase6_Design_v1.md` (§A).
- **Description:** The post-review Phase 6 design — prior-elicitation protocol
  (OD-1 A1), own-prior conflict-cell construction rules, the pre-registered E1′
  neutral-gradient endpoint, the standing digestibility finding, and the path to
  paper — is drafted and awaits the Lead Investigator's §A signature.
- **Can implementation continue without an answer?** Docs/design: done (zero spend).
  Any Phase 6 build or run: **no** — blocked until §A is signed.

---

## Q-P6-2 · Prior-elicitation execution sign-off — ✅ RESOLVED (§B authorized)

- **Resolution (2026-07-03):** RESOLVED — §B signed by the Lead Investigator (Hari K):
  **Authorize.** Scope = §2 as modified (v1.1 stability rule; 10 primary + up to 3
  standby contexts); cost ≈ $0.004 (up to ≈ $0.005 with standby); **hard cap $0.25**;
  model pin `gpt-4o-mini-2024-07-18` (fallback `gpt-4o-mini`, actual recorded).
  **The elicitation runner build/run remains a separate authorization**, to be issued
  after the repository hygiene phase completes.
- **Module:** `docs/decisions/Phase6_Design_v1.md` §2/§B.
- **Description:** Per the Q-CONF-2 ruling, the one-time, frozen prior-elicitation
  step (10 fixed contexts, 40 calls, ≈ $0.004, proposed cap $0.25) requires the Lead
  Investigator's **separate** sign-off (§B) before any implementation or live call.
- **Can implementation continue without an answer?** The elicitation step (code +
  run): **no** — blocked until §B is signed. Everything else in the packet is design.
