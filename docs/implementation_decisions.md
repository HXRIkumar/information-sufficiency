# Implementation Decisions Log

Engineering decisions made during implementation that are **not explicitly
dictated** by the frozen specifications. Each entry is traceable and reversible
unless stated otherwise. Research, hypotheses, methodology, and experiments are
unchanged; these are software-engineering choices only.

---

## 2026-06-27 · Phase 2 · Planted truth as a separate record stream

**Decision.** Planted ground truth (`regime`, `conflict`, `known_correct`) is
stored in a new `PlantedTruthRecord` keyed by `instance_id`, not as fields on the
frozen `InstanceRecord`.

**Reasoning.** Phase 1 `InstanceRecord` is frozen; and the truth/measurement
separation (Prototype Design v1 §11) requires the agent-facing instance to never
carry `regime`/`conflict`/`known_correct`.

**Alternatives considered.** (a) Add fields to `InstanceRecord` — rejected:
modifies frozen Phase 1 and leaks truth into the measurement record. (b) A side
dict — rejected: not provenanced/append-only.

**Why chosen.** Honors both the freeze and the separation invariant; joins by
`instance_id` exactly as the evaluation engine will.

**Reversible.** Yes (additive schema).

---

## 2026-06-27 · Phase 2 · Identities enforced in `PlantedTruth`

**Decision.** `conflict ⟹ DC` and `PD ⟹ agree` are enforced by a `model_validator`
on `PlantedTruth`, failing at construction.

**Reasoning.** Methodology v1 §3 structural identities; single enforcement point.

**Alternatives.** Validate in the generator only — rejected (could be bypassed).

**Why chosen.** Fail-fast, single source of truth.

**Reversible.** Yes.

---

## 2026-06-27 · Phase 2 · No numpy dependency for generation

**Decision.** Synthetic generation uses `SeedRegistry.python_rng` (stdlib
`random`), not numpy.

**Reasoning.** Phase 1 left numpy optional; keeps dependency surface minimal and
generation deterministic across the documented Python range.

**Alternatives.** numpy Generator — rejected (adds a hard dependency for minimal
gain at Phase 2 scale).

**Why chosen.** Minimal, deterministic, reproducible.

**Reversible.** Yes (could swap to numpy if a later phase needs it).

---

## 2026-06-27 · Phase 2 · Applicability predicates cover feature-type gating

**Decision.** The decision registry's applicability predicates encode both
label-level rules (target-encoding-needs-target; raw-`log`-needs-positivity) and
feature-type gating (transform/outlier ⟸ numeric; encoding ⟸ categorical;
imputation ⟸ missingness; type-inference ⟸ always).

**Reasoning.** Methodology v1 §5 ("decision type genuinely applies") and Oracle
Design v1 §4 (applicability filtering → `|A_t| < 2` non-comparative, F4). The
feature-type gate is what makes the non-comparative path reachable.

**Alternatives.** Label-only filtering — rejected: leaves the non-comparative
path unreachable and admits nonsensical instances (e.g. encoding a float).

**Why chosen.** Faithful to the frozen specs; standard, uncontroversial rules.

**Reversible.** Yes.

---

## 2026-06-27 · Phase 2 · `log` non-positivity handled by exclusion

**Decision.** When a numeric feature is not strictly positive, the raw `log`
label is excluded from `A_t` (rather than substituting a shifted variant).

**Reasoning.** The frozen `A_t` for transform contains a single `log` label; a
shifted variant is an oracle-side parameterization, not a new label. Oracle
Design v1 §4 explicitly permits "exclude **or** use the canonical shifted
variant".

**Alternatives.** Introduce a `log_shifted` label — rejected (edits the frozen
taxonomy).

**Why chosen.** Keeps the taxonomy frozen; defers shifting to the oracle.

**Reversible.** Yes (oracle can parameterize `log` shifting later).

---

## 2026-06-27 · Phase 3 · Representation renderer uses storage dtype only, never `logical_type`

**Decision.** The representation builder decides numeric-vs-categorical
presentation (and everything else) from a column's **storage `dtype`** only. It
never reads `logical_type`. Numerically-encoded categoricals (storage `int`,
`logical_type="categorical"`) are therefore rendered with **numeric** statistics.
To still expose the distributional signal, numeric stats include `n_unique`.

**Reasoning.** `logical_type` is a truth-side construction fact (it is what the
agent must *infer* for the DC-conflict cell). Using it to shape the agent-facing
view would leak the planted label into the representation, breaking the
truth/measurement separation and invalidating the H3 conflict design. The
distributional evidence that *legitimately* distinguishes DC from PD (few
distinct repeated integers) is surfaced via numeric stats + `n_unique` at L0–L2
and is absent at L3 — exactly the evidence boundary the study measures.

**Alternatives.** (a) Present categorical stats for logical categoricals —
rejected: leaks truth. (b) Omit `n_unique` — rejected: hides the legitimate
distributional signal the experiment depends on.

**Why chosen.** Preserves separation and the evidence boundary simultaneously.

**Reversible.** Yes, but changing it risks reintroducing leakage — change with
care.

---

## 2026-06-27 · Phase 3 · L3 omits declared value domains

**Decision.** L3 renders column name + storage dtype + documented semantic.
Declared "value domains" (Methodology v1 §6) are omitted because the Phase 2
`ColumnSpec` carries no declared domain field.

**Reasoning.** Deriving value domains from the data would inject distributional
evidence into L3, violating the evidence boundary (L3 withholds all
distributional/relational evidence). Only *schema-declared* domains belong at L3,
and none are declared yet.

**Alternatives.** (a) Add a `value_domain` field to `ColumnSpec` and populate it
in the generator — deferred to `docs/future_notes.md`: it must be done without
leaking the categorical nature of misleading-name cells, which needs care. (b)
Derive from data — rejected (leaks distributional evidence).

**Why chosen.** Keeps L3 faithful (schema-only) and avoids leakage; the omission
is a documented, additive-later limitation.

**Reversible.** Yes (additive `ColumnSpec` field later).

---

## 2026-06-27 · Phase 3 · L1 default sample size = 10

**Decision.** The L1 row sample defaults to 10 rows (configurable per builder).

**Reasoning.** The ladder's exact L1 size is a deferred parameter (Methodology v1
§22 Q4). A small, fixed default is sufficient for deterministic infrastructure
now and is overridable by config.

**Alternatives.** Larger/percentage-based sample — deferred to pilot (Q4).

**Why chosen.** Minimal, deterministic, configurable placeholder.

**Reversible.** Yes (set by config; finalized at pilot per Q4).

---

## 2026-06-27 · Phase 3 · `Representation` is a re-derivable value object, not a persisted record

**Decision.** `Representation` is a frozen pydantic value object, not a
`Record` subclass written to the append-only store.

**Reasoning.** Representations are pure deterministic functions of
`(dataset, feature, level, render_seed)`; the `ElicitationRecord` already stores
`level` and `render_seed`, so any representation is exactly reconstructible. The
"everything is a record" principle (Prototype Design v1 §1) targets *measurements*
(elicitations, oracle scores, labels), not re-derivable inputs.

**Alternatives.** Persist every representation as a record — rejected: redundant
storage of re-derivable artifacts.

**Why chosen.** Avoids redundant storage while preserving reconstructibility.

**Reversible.** Yes (a record wrapper can be added if a later phase wants it).

---

## 2026-06-27 · Phase 4A · Leakage isolation guaranteed by physical subsetting (not convention)

**Decision.** `DataView` physically holds only one fold's rows, and `LeakageGuard`
is the only sanctioned fit/apply pathway: `fit` receives a train-only view, the
consumed indices are recorded and audited against the train fold, then the fitted
state is applied to held-out rows.

**Reasoning.** Oracle Design v1 §5/§13 U3 require data-dependent steps to fit on
the train fold only; "the oracle fitting all data is a correctness bug". A
convention is not enough for the highest-stakes invariant — the view makes test
rows physically unreachable during fit.

**Alternatives considered.** (a) Convention + code review — rejected (not
enforceable). (b) Runtime monkey-patching of `Dataset.load` during fit — rejected
(fragile, intrusive). (c) A behavioral invariance probe as the *primary* guard —
rejected: under a view-only API it is vacuous (perturbing test rows can't change a
train-only view), and it can't see steps that capture external state.

**Why chosen.** Structural isolation is airtight for any step using the API; the
index audit is a belt-and-braces second check.

**Reversible.** The mechanism can evolve, but the train-only-fit guarantee must be
preserved by any replacement.

---

## 2026-06-27 · Phase 4A · Leakage guard ships the substrate, not decision-application steps

**Decision.** `oracle/leakage.py` defines the `DataDependentStep` interface +
guard; the concrete steps used to exercise it (a correct and a leaky mean-imputer)
live in `tests/oracle/test_leakage.py`, not in `src`.

**Reasoning.** Phase 4A forbids candidate scoring / decision application (that is
E-1/4B). The guard only needs an interface to protect; concrete steps are supplied
by callers/tests.

**Alternatives.** Ship reference steps in `src` — rejected (scope creep into 4B).

**Why chosen.** Keeps 4A to interfaces + guard + structures + skeleton.

**Reversible.** Yes (4B will add real steps behind the same interface).

---

## 2026-06-27 · Phase 4A · `make_folds` is unstratified round-robin

**Decision.** `make_folds` deterministically shuffles (seeded via `derive_seed`)
and assigns rows round-robin to `k` test blocks; train = complement.

**Reasoning.** Stratified folding needs the task target and is a downstream-
procedure concern (Oracle Design §5), which is Phase 4B. A correct, deterministic,
disjoint-covering split is sufficient for the 4A isolation substrate.

**Alternatives.** Stratified k-fold now — rejected (needs target + metric, 4B).

**Why chosen.** Minimal, correct, deterministic; isolation does not depend on
stratification.

**Reversible.** Yes (4B can add stratified/repeated folding).

---

## 2026-06-27 · Phase 4A · `scoring_enabled` master switch defaults False

**Decision.** `OracleConfig.scoring_enabled` defaults to `False`, and
`Oracle.score_instance` raises `NotImplementedError` regardless. Flipping the flag
still raises in 4A.

**Reasoning.** Belt-and-braces guarantee that the 4A skeleton cannot emit a
correctness verdict before the 4B scoring path (and its acceptance gate) exist.

**Alternatives.** No flag — rejected (less explicit boundary).

**Why chosen.** Makes the 4A/4B boundary explicit and accident-proof.

**Reversible.** Yes (4B enables scoring behind the acceptance gate).

---

## 2026-06-27 · Phase 4A · Oracle reuses the Phase 2 candidate taxonomy

**Decision.** `oracle/candidates.py` is a thin adapter over
`instances.decisions` (the frozen `A_t` + applicability), not a re-definition.

**Reasoning.** Single source of truth for the taxonomy; Oracle Design §4 says
`A_t` is "read from a canonical registry" — which Phase 2 already is.

**Alternatives.** A separate oracle `A_t` — rejected (duplication / drift risk).

**Why chosen.** No duplication; the oracle and instance generator agree by
construction.

**Reversible.** Yes.

---

## 2026-06-27 · Phase 4B · scikit-learn + scipy + numpy added as core dependencies

**Decision.** Added `scikit-learn>=1.4`, `scipy>=1.11`, `numpy>=1.26` to core
`dependencies` (not an optional extra).

**Reasoning.** Oracle Design v1 §5 requires a gradient-boosted-tree downstream
family + a paired statistical-indifference test; these implement the *frozen*
design. The oracle is core to the prototype (Prototype Design v1 §13), and CI
installs `.[dev]` (which includes core), so core placement keeps CI green.

**Alternatives.** (a) optional `oracle` extra — rejected (CI/datasets imports get
fiddly); (b) hand-rolled learners/stats — rejected (error-prone in the most
correctness-critical code).

**Why chosen.** Standard, reviewable, deterministic (fixed `random_state`).

**Reversible.** Hard to remove once the oracle depends on it; the *choice of
estimators* remains config-driven.

---

## 2026-06-27 · Phase 4B · Decision transforms fit only through the train DataView

**Decision.** Every `DecisionTransform` (the realisation of an `A_t` label) fits
its parameters from the train `DataView` only; the pipeline assembler obtains
views via the Phase 4A `LeakageGuard` and audits the consumed indices.

**Reasoning.** Extends the 4A leakage guarantee to the whole feature matrix (the
studied decision *and* the reference encodings of other columns).

**Alternatives.** Fit sklearn transformers on full data then split — rejected
(textbook leakage).

**Why chosen.** Train/test isolation by construction; the V2 leakage probe (held-
out imputation uses the train mean) is now demonstrated end-to-end.

**Reversible.** No — this is the load-bearing correctness invariant.

---

## 2026-06-27 · Phase 4B · Parameter-frozen transforms; degenerate inputs degrade, not crash

**Decision.** Hyperparameters are fixed (e.g. KNN k=5, target-encoding smoothing
10, winsor 1/99 pct, quantile seed 0). Non-numeric values fed to a numeric path
coerce to NaN → mean-impute → constant (a correctly *poor* score), never an error.

**Reasoning.** Oracle Design v1 §4 freezes hyperparameters so `A_t` is finite and
correctness well-defined; degenerate candidates must score poorly, not abort the
instance (failure-handling U13).

**Alternatives.** Per-decision tuning — rejected (masks decision quality, §11 T2).

**Reversible.** Hyperparameter values are isolated constants; changing them is a
versioned change to `A_t`.

---

## 2026-06-27 · Phase 4B · ScoringOracle subclasses the frozen Oracle (4A untouched)

**Decision.** Real scoring lives in `ScoringOracle(Oracle)` in a new module; the
frozen 4A `Oracle.score_instance` still refuses. The 4B acceptance status lives in
a new `acceptance.py`, not in the frozen `validation.py`.

**Reasoning.** Respects the Phase 4A freeze while delivering 4B.

**Alternatives.** Edit `Oracle`/`validation.py` in place — rejected (modifies a
frozen phase).

**Reversible.** Yes.

---

## 2026-06-27 · Phase 4B · τ test = one-sided paired t-test on (Δ − δ) with Holm

**Decision.** Acceptability uses a one-sided paired t-test of per-seed differences
`Δ_s = Q_{a*,s} − Q_{a,s}` against the indifference margin `δ`, with Holm
step-down across the `|A_t|−1` comparisons; zero-variance/`<2`-seed cases are
handled explicitly.

**Reasoning.** Oracle Design v1 §7 (paired test, equivalence framing, Holm
multiplicity). Wilcoxon is named as an alternative when normality is doubtful.

**Alternatives.** Wilcoxon signed-rank — deferred as a config option (t-test is
the §7 default); fine for the small per-seed samples here.

**Reversible.** Yes (the test is isolated in `tau.py`).

---

## 2026-06-27 · Phase 4 (labeler) · Synthetic ρ/κ from planted truth; a_prior deferred

**Decision.** `label_synthetic` reads ρ/κ directly from `PlantedTruth`;
`label_real` derives κ (`a_prior` vs `a*`) and ρ (DC-signal or κ=conflict),
enforcing `conflict ⟹ DC`. The schema-only `a_prior` rule wording is a
`NotImplementedPriorEngine` placeholder (Q5).

**Reasoning.** Synthetic labels are by construction (Methodology v1 §11–§12); the
prior rule wording is pilot-deferred (Q5), so it is isolated behind an interface.

**Alternatives.** Invent a rule set — rejected (research decision). Skip the
labeler — rejected (the synthetic path is decision-free and useful).

**Reversible.** Yes (drop in a concrete `PriorRuleEngine` when Q5 lands).

---

## 2026-06-27 · OD-1 · Primary view = top-level OracleRecord fields (backward-compat, no regression)

**Decision.** The OD-1 "primary (model-robust) view" is the `OracleRecord`'s existing
top-level correctness fields (`a_star`/`acceptable_set`/`correctness`/`determinate`/
`indeterminacy_reason`), additionally mirrored in a structured `primary_view`. The
new `secondary_view` is a separate field that never overwrites the primary.

**Reasoning.** The pre-OD-1 flat fields were *already* computed from HistGB alone
(the secondary RF only fed an aggregate, never τ). So making them the primary view is
a no-op for the primary computation → U9/V1 cannot regress. The two views stay
strictly separate (OD-1 D2 circularity defense).

**Alternatives.** Replace flat fields with only `primary_view`/`secondary_view` —
rejected (churns existing tests + the round-trip verifier for no behavioural gain).

**Reversible.** Yes (the flat fields could later be derived from `primary_view`).

---

## 2026-06-27 · OD-1 · Per-family correctness uses the primary metric (balanced accuracy) for both families

**Decision.** Both correctness-defining families (HistGB, LR) compute a*/acceptable/
determinacy with the **primary metric (balanced accuracy)**. macro-F1 stays the
declared secondary metric (sensitivity), not used for the per-family verdict.

**Reasoning.** D3's "model-dependent" verdict must isolate *model class*; pairing a
different metric per family would conflate metric- and model-dependence. (OD-1 D1
lists the metrics but leaves the per-family correctness metric underspecified.)

**Alternatives.** Pair HistGB+balanced / LR+macro-F1 (the pre-OD-1 family↔metric
pairing) — rejected for the classification (confound). Logged for ratification
(Q-OD-1 / OD-1_harness.md §4).

**Reversible.** Yes (config-level: it is the `primary_metric`).

---

## 2026-06-27 · OD-1 · "Exactly one family determinate" → model_dependent

**Decision.** `classify_secondary` returns `model_dependent` when the families
diverge — both determinate with differing acceptable sets **or** exactly one family
determinate (the transform cell). `globally_determinate` requires both determinate +
equal sets; `indeterminate` requires neither.

**Reasoning.** D3's three iff-clauses don't literally name the "one determinate"
case, but OD-1 STEP-8 expects the transform cell (HistGB-indeterminate,
LR-determinate) to be model-dependent, and D3's intent is "family divergence is a
reported outcome." A fourth category would extend the three-way taxonomy (disallowed).

**Alternatives.** A distinct 4th category — rejected (changes the taxonomy). Logged
for ratification (Q-OD-1).

**Reversible.** Yes (isolated in `classify_secondary`).

---

## 2026-06-27 · OD-1 · LR harness = the existing reference pipeline; studied feature untouched

**Decision.** The L2-LR runs on the same per-fold matrix HistGB consumes
(`assemble_fold`): the reference pipeline encodes+scales the **non-test** columns
(the declared harness), and the studied-feature block is the candidate decision's
output, **not** scaled/encoded by the harness. No separate LR code path.

**Reasoning.** Contamination-free by construction for every decision_type
(`assemble_fold` structurally skips the studied feature in its harness loop) — in
particular it does not standardize the feature under test for a `transform` instance
(which would make `none ≈ standardize`). Full argument in `docs/decisions/OD-1_harness.md`.

**Alternatives.** Add LR-specific scaling of the studied block — rejected (contaminates
the transform decision). Distance-based learner — rejected per OD-1 §justification.

**Reversible.** The harness is provisional and **awaits human ratification**
(`docs/decisions/OD-1_harness.md`).

---

## 2026-06-27 · OD-1 · LogisticRegression uses scikit-learn's default L2 penalty

**Decision.** `LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000,
random_state=seed)` — `penalty` is omitted (L2 is the default).

**Reasoning.** Passing `penalty="l2"` emits a deprecation FutureWarning in
scikit-learn ≥1.8; omitting it keeps the model L2-regularized (per OD-1 D1) and
warning-free. `max_iter=1000` ensures convergence on unscaled studied blocks (e.g.
`transform=none`); convergence warnings are suppressed during fit.

**Reversible.** Yes (estimator hyperparameters are isolated in one factory).
