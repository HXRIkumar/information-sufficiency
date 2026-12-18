# Future Architecture Notes

Observations discovered during implementation that may affect **later phases**.
These are **recorded, not implemented**. Nothing here changes the frozen research.
Each note says which phase it bears on and what to validate/decide.

---

## N1 · ⚠️ DC-conflict planted semantic may be insufficiently deceptive (affects Phase 4/5, H3)

**Where.** `datasets/synthetic.py`, the `region_code` cell.

**Observation.** The DC-conflict cell is a numerically-encoded categorical
(storage `int`, `logical_type="categorical"`). Its planted **semantic** is
currently `"geographic region, stored as an integer code"`. When rendered at L3
(schema + semantics), that semantic arguably *reveals* the categorical nature —
which is exactly what the misleading-name device (Methodology v1 §9; Research
Decisions v1 Q7) intends to *hide* so the schema-prior leans numeric. If L3 gives
the answer away, the agent may not over-rely on the prior, and the synthetic
DC-conflict cell — the engine of H3 — could be undetectable at the pilot.

**Why not changed now.** Choosing the exact deceptive wording is a research/data
design decision (what the schema-prior *should* imply), validated at the pilot
(Prototype §15 explicitly tests DC-conflict detectability). Silently rewording
planted research data overnight would overstep "do not redesign the research".

**Action for next phase.** At the pilot (Phase 5 H1), verify the DC-conflict cell
is detectable at L3. If not, make the semantic genuinely numeric-leaning (e.g.
"ordinal regional index") so the schema-prior misleads toward `leave_as_numeric`
while only the data reveals it is nominal. The renderer already withholds
`logical_type`, so the only remaining lever is the planted semantic wording.

---

## N2 · Declared value domains for L3 (affects Phase 3 completeness / Phase 4)

**Where.** `datasets/manager.py` `ColumnSpec`; `representation/builder.py` L3.

**Observation.** Methodology v1 §6 lists "value domains" as L3 content. The
current `ColumnSpec` has no declared-domain field, so L3 omits value domains (see
`implementation_decisions.md`). Deriving them from data would leak distributional
evidence into L3.

**Action.** When real datasets / declared schemas arrive, add an optional
`value_domain: tuple[str, ...] | None` to `ColumnSpec` (schema-declared allowed
values only) and surface it at L3. **Caution:** for misleading-name cells, express
the domain as a numeric range, not an enumerated category set, or it re-leaks the
categorical nature (interacts with N1).

---

## N3 · L1/L2 are partially ordered — evaluation must report them separately (affects Phase 5/6)

**Where.** Methodology v1 §6 (⚠️ non-nesting); Prototype Design v1 §6.

**Observation.** The ladder is *not* strict set inclusion: L2 can surface
properties (skew, multimodality) an L1 sample obscures, so L1 and L2 are partially
ordered for some decision types. The builder already renders L1 and L2
independently and `levels.py` marks `{L0,L2,L3}` primary vs `{L1,L4}` secondary.

**Action.** The evaluation engine (G1) and figures (F2) must report L1 and L2
*separately* where their order is decision-type-dependent, with a per-type
justification table — do **not** collapse them into one monotone curve.

---

## N4 · Phase 4 (Oracle) prerequisites — requires research decisions + a dependency decision

**Where.** Oracle Design v1 in full; Roadmap Phase 4 (E-1…E-7, F1, F2).

**Observation / why Phase 4 was not started overnight.** Phase 4 is the
correctness-defining truth subsystem and crosses several thresholds that need
human/research input:

1. **τ parameters `(α, δ)` are postponed to the pilot** (Research Decisions Q3) —
   a genuine research decision.
2. **Downstream model family** (Q8) and **per-dataset metric** are not yet fixed —
   research/config decisions.
3. **A new heavy dependency** (a downstream learner — scikit-learn — and a stats
   library — SciPy — for the paired τ test and Holm correction) would be
   introduced. That is a significant engineering decision, currently the project
   depends only on `pydantic` + `pyyaml`.
4. **Leakage safety (U3/V2)** is "the single highest-stakes test in the build" — a
   subtle bug "silently inverts correctness for every hypothesis". This warrants
   human review, not unattended overnight implementation.

**Action.** Before Phase 4: confirm τ band parameters' source (pilot), the
downstream family + metric, and approve adding `scikit-learn`/`scipy` (or a
deliberately minimal hand-rolled learner). Build E-1's train-fold-only fit and its
leakage guard (U3) **first** and review it before anything consumes the oracle.

---

## N5 · Representation persistence / raw-input snapshot convention (affects Phase 5)

**Where.** `representation/builder.py`; `common/schemas.py` `ElicitationRecord`.

**Observation.** `Representation` is intentionally not a persisted record (it is
re-derivable from `(dataset, feature, level, render_seed)`). `ElicitationRecord`
already stores `level` and `render_seed`, so any view is reconstructible.

**Action.** When the agent runs (Phase 5 D1), embed `Representation.render_text()`
into `ElicitationRecord.raw_prompt` (alongside the task framing) so the exact
agent input is snapshotted verbatim (reproducibility MR5), without needing a
separate representation store.

---

## N6 · Cross-Python-version float determinism (low risk, affects all phases)

**Observation.** Dataset content hashing and L2 statistics serialize floats via
their string form. This is deterministic within a Python version and stable across
the supported range for the simple operations used (`random.gauss`,
`statistics.fmean/stdev`), but bit-for-bit float determinism across very different
CPython versions is not guaranteed.

**Action.** Reproducibility claims should pin the Python version (already captured
by `provenance.capture_environment`). If exact cross-version hash stability is ever
required, round stored floats to a fixed precision before hashing.

---

## N7 · Leakage guard — scope of the guarantee (affects Phase 4B)

**Where.** `oracle/leakage.py`.

**Observation.** The leakage guard guarantees train/test isolation **structurally**:
`fit` only ever receives a `DataView` that physically contains the train rows, and
the guard audits the consumed indices against the train fold. This is airtight for
any step that reads its data through the provided view. A purely *behavioral*
invariance probe (perturb test rows → fitted state unchanged) was deliberately
**not** adopted as the primary mechanism because, under a view-only API, it is
vacuous (the train view is unchanged by test-row perturbation) and cannot detect a
step that captures external state outside the guard's pathway.

**Action for Phase 4B.** When E-1 wires real decision-application steps, they MUST
fit exclusively through `LeakageGuard.fit_apply` (never read `Dataset.load()`
directly inside `fit`). Add a lint/review check that decision steps don't import or
close over the full dataset. The V2 end-to-end probe (Q penalizes a leaking
decision) completes once downstream scoring exists — it is currently
`NOT_IMPLEMENTED` in the acceptance report.

---

## N8 · Labeler needs `a_prior` (affects Phase 4 F1/F2)

**Where.** `datasets/synthetic.py` `PlantedTruth`; future `labeling/`.

**Observation.** `PlantedTruth` records `regime`, `conflict`, `known_correct` but
not `a_prior` (the prior-implied decision). For synthetic conflict cells,
`κ = conflict` means `a_prior ≠ a*`, but the specific `a_prior` is not stored, so
the labeler cannot emit it without either the Q5 rule set or planting `a_prior`.

**Action.** Before the labeler, decide (Q-LABEL-1): draft the schema-only prior
rule set (Q5), or add an optional `a_prior` to the synthetic manifest. Either is a
research-data decision, so the labeler was not started this session.

---

## N9 · Oracle τ test: Wilcoxon fallback + multi-family aggregate (affects Phase 5/6)

`tau.py` uses a one-sided paired **t-test** (Oracle Design §7 default). §7 also
names **Wilcoxon signed-rank** when normality is doubtful, and acceptability on the
**aggregate across families** (currently the primary family drives the band; the
secondary is reported per-candidate). When the pilot sets `S` (seed count), revisit:
(a) add a config switch for Wilcoxon; (b) aggregate Q across families for the band.
Both are localized to `tau.py`/`downstream.py`.

## N10 · Regime-sensitivity perturbation family (affects Phase 4 acceptance / pilot)

E-6 ships one admissible `E(d)` perturbation (`perturb_feature_distribution`:
value permutation, schema-preserving) and detects "a* **or** 𝒜* changes". Oracle
Design §6 anticipates a richer family (reshape distribution, alter missingness
mechanism, change feature–target relation). U10's "flips for DC, **not** for PD"
needs a discoverable PD fixture (tied to Q-4B-4). Expand the family + add a PD
fixture when discoverable cells exist.

## N11 · Downstream is classification-only (affects real-arm Phase 5/6)

`downstream.py` assumes a classification target (balanced accuracy / macro F1).
Regression targets (RMSE/MAE, Oracle Design §5) are not yet supported. Add a
task-type branch + regression metrics when real datasets with regression targets
arrive. The synthetic arm is classification, so this does not block the pilot.

## N12 · Cache is in-memory only (affects scale, not correctness)

`OracleCache` is in-memory. Oracle Design §8 wants a flat content-addressed store
under `runs/.../oracle_cache/` for cross-run reuse. The key scheme already includes
`code_version`; wrapping it with a JSON/parquet flat-file backend is a drop-in
extension for the confirmatory run (Phase 6).

## N13 · Two open-weight AgentAdapters for H2 (Q8) — not built now

**Where.** `agents/` (a new adapter per open-weight lineage); `pilot/runner.py` (by
injection).

**Observation.** Research Decision **Q8** requires ≥3 diverse agent model families
(1 frontier + ≥2 open-weight lineages) for the cross-family hypothesis **H2**. Only
the frontier OpenAI adapter exists (Phase 5A). The `AgentAdapter` contract is
deliberately vendor-neutral (`decide`/`model_version`; optional `SupportsSampling`),
and `run_pilot` takes the adapter by injection, so adding open-weight adapters is a
drop-in.

**Action.** When the open-weight lineages are chosen + pinned (Q-PILOT-2), add one
`AgentAdapter` per lineage in `agents/`, keep the env-only-secrets / lazy-import
pattern, and run the same `pilot.runner`/`join`/`metrics` over each. **H2 is out of
scope until then.**

## N14 · Confirmatory statistics (Q12) — post-pilot only

**Where.** future `stats/` (placeholder exists); consumes E3 `JoinedEvaluation`s.

**Observation.** Phase 5B computes **descriptive** metrics only (E4). The confirmatory
tests — mixed-effects models, McNemar (paired level comparisons), DeLong (AUC), and
bootstrap CIs — are explicitly **post-pilot** and were not built: they require the
ratified thresholds/design (Q-PILOT-1) and the pilot-estimated variance.

**Action.** After the pilot, add a `stats/` module operating on the joined
evaluations (which already carry per-instance/level correctness under both views,
confidence, and dispersion). Do not build confirmatory statistics before the pilot
calibrates `(α, δ)` (Q-4B-1) and the design is ratified.

## N15 · φ regime predictor (Q13) — capture inputs later, not now

**Where.** future `predictor/` + `features/` (placeholders exist).

**Observation.** The φ predictor (predicting an instance's regime/determinacy from
cheap features) is **Q13**, post-pilot. No feature extraction beyond what already
exists was added in Phase 5B (forbidden by scope). The E3 join already exposes the
per-instance determinacy class and both confidence signals, which are natural label
inputs for φ later.

**Action.** When φ is in scope, derive its feature inputs from the existing
representation/oracle records; do not let φ feature-engineering leak into the
elicitation path (it stays measurement-side and must not import the truth side).

## N16 · Token estimation for live planning under-counts numeric tables (affects budgeting)

**Where.** `evaluation/live_run.py` `build_plan` (chars/4 heuristic).

**Observation (2026-07-02 pilot).** Actual prompt tokens were ≈ 2.2× the chars/4
estimate (104,940 vs 47,032) — L0's 400 raw numeric rows tokenize much denser than
prose. Output tokens were *over*-estimated (terse JSON ≈ 14 tokens/completion vs 40
allowed). Total cost stayed trivially within the cap, so no harm this run.

**Action.** For confirmatory-scale planning, use a real tokenizer (e.g. tiktoken) or a
≥ 2.5× margin on table-heavy prompts; keep the hard-cap guard regardless.

## N17 · L0 "presentation sufficiency" ≠ information sufficiency (affects confirmatory H1 design)

**Where.** Pilot observation (`docs/Pilot_Report_v1.md` §6.2); interacts with N3.

**Observation (2026-07-02 pilot, post-hoc).** On the DC-conflict cell the agent read
the categorical nature of `region_code` from the L2 statistic (`unique=8`) but **not**
from 400 raw rows at L0 — nominally richer information was *used worse*. The ladder's
information ordering (L0 ≻ L2) is not an ordering of what the agent can digest.

**Action.** The confirmatory design should distinguish "evidence withheld" (L3) from
"evidence present but undigested" (L0 vs L2 contrast) when operationalizing H1 —
e.g. report L0 and L2 separately (as N3 already requires for L1/L2) and consider an
explicit digestibility analysis. Do not silently collapse L0/L2 into "evidence
present". Also note DC-agree cells whose correct decision equals the canonical prior
guess (income → log) cannot separate evidence-use from prior-following — plant
non-canonical agree-cells or treat DC-agree as a control.

## N18 · Sampling budget: prefer larger k over larger K on synthetic cells (affects confirmatory sizing)

**Where.** Pilot variance summary (`docs/Pilot_Report_v1.md` §2).

**Observation (2026-07-02 pilot).** Decision-pass variance across K=2 independent runs
at temperature 0 was **zero** (9/9 identical decisions, confidence Δ = 0.0), while the
k=5 sampling pass was the only noise source (rep-to-rep agreement |Δ| up to 0.40).

**Action.** In the confirmatory study keep K small (2–3, as a reproducibility check)
and raise the sampling pass to k ≥ 10 for stable dispersion estimates; revisit if the
confirmatory models are less deterministic at temperature 0.

## N19 · One-hot round-trip needs ≥ ~25 rows/category at n=400 (affects cell design)

**Where.** `confirmatory/suite.py` (`_ENC_K`); offline D4 verification 2026-07-02.

**Observation.** An encoding cell at K=40 (10 rows/category, n=400) **failed round-trip
integrity**: the oracle's primary acceptable set was `{target}` alone — the planted
`one_hot` is sample-starved (40 sparse columns) and measurably underperforms smoothed
target encoding for the tree family. At the pilot-verified K=8 (50 rows/category) the
round-trip holds. Preserved artifact: `d4_verification_encK40_rejected.json`.

**Action.** When designing categorical cells, keep rows-per-category ≳ 25 at n=400 (or
scale n with K), and always re-verify round-trip integrity offline before planting a
truth — a planted "correct" that the oracle cannot discover invalidates the cell, not
the oracle.

## N20 · Oracle-side D4 ≠ agent-side level sensitivity (affects Phase 6 endpoint design)

**Where.** Confirmatory run 2026-07-03 (`docs/Confirmatory_Report_v1.md` §3/§7).

**Observation.** Both D4-verified trap families produced **null** pre-registered
level contrasts, for opposite reasons: the datetime family **floored** (the agent
never chooses `datetime` for an opaque-named column at any level — evidence present
but never used, confidence rising as evidence is withheld), and the missingness
family **ceilinged** (the agent's natural prior, mean/median imputation, sits inside
the tree-view acceptable set, so it is "correct" at every level without evidence).
A trap that is real in the ground truth is not automatically *visible to the
endpoint* in the agent's decision distribution.

**Action.** Phase 6 endpoints must be pre-registered where behavior can vary:
decision-share gradients (the neutral-prior cell showed log-share 92 % → 54 % → 0 %
across L0→L2→L3 — the study's cleanest evidence-use signal) and LR-view contrasts;
wide-acceptance primary-view contrasts belong in secondaries. Screen candidate cells
for floor/ceiling *behaviorally* before scaling — which interacts with Q-CONF-2.

## N21 · The agent's prior ≠ the classical prior (affects any H3 redesign; see Q-CONF-2)

**Where.** Confirmatory run 2026-07-03; `dc_conflict_missingness`.

**Observation.** The planted `a_prior = drop_rows` (classical listwise-deletion
convention) was adopted **0/288** times; the agent's empirical prior is mean/median
imputation (288/288). Over-reliance defined as "adopted the planted prior" is
structurally null when the planted prior mismodels the agent's actual prior.

**Action.** Before any Phase 6 H3 design, obtain the Lead Investigator's ruling on
Q-CONF-2 (may `a_prior` be defined from a measured agent prior, or is that D5
trap-tuning?). Until ruled, H3 stands in its narrowed model-class-specific form,
which replicated decisively (RD +0.917, p = 4.8e-7).
