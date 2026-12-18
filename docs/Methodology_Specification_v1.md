# Methodology Specification v1

**Project (working name):** AURA — research track
**Operationalizes:** Research Specification v1 (frozen). RQ, hypotheses (H1–H4), and the unit of analysis are inherited unchanged.
**Version:** 1.0
**Date:** 26 June 2026
**Status:** Scientific methodology only. **No software architecture, system design, or implementation detail.** Residual decisions that require human or pilot input before implementation are collected in §22.

**Reading note.** This document commits to defensible methodological choices for the open questions left in RS v1 §17. Where a value cannot be fixed without a pilot or a budget decision, a principled placeholder is given and the exact value is deferred to §22 (flagged ⚠️). No empirical claim is asserted here; the document specifies how claims will be tested.

---

## 1. Research Methodology Overview

The study is a controlled, instance-level empirical investigation with a modest decision-theoretic frame. It measures, for autonomous tabular-preprocessing **decision instances**, (i) how decision correctness varies as dataset-specific information is withheld (an *information-ablation* design), (ii) whether each instance's *regime* — prior-decidable (PD) vs data-contingent (DC) — can be predicted in advance and whether that prediction is stable across model families, (iii) whether agents over-rely on priors when priors conflict with the data, and (iv) whether agent confidence tracks information sufficiency.

Three design pillars keep the study non-circular and non-trivial:

1. **Regime labels are assigned independently of the agent ablation.** The label ρ(d) comes from ground truth (synthetic construction) or an oracle counterfactual (real data); the ablation separately measures the *agent's* behavior. The two are never the same operation (mitigates the circularity threat, RS v1 §14).
2. **The corpus is balanced and its base rate is reported.** Both prior-agreeing and prior-conflicting instances are included, so the prior-over-reliance result (H3) cannot be an artifact of selecting on the outcome (RS v1 §16).
3. **Every behavioral effect is replicated across ≥2 model families.** This converts "a property of one model" into a transfer claim and is the load-bearing requirement for H2 (RS v1 §15).

The design combines a **synthetic/controlled arm** (high internal validity, known ground truth) with a **real-data arm** across multiple domains (external validity, memorization-controlled). Findings are reported only where both arms agree or where divergence is explained.

---

## 2. Formal Problem Definition

Let `D` be a tabular dataset with feature set `F(D)`. Let `T` be the set of preprocessing **decision types** in scope (§4, finalized in §22). A **decision instance** is `d = (t, f, D)` with `t ∈ T`, `f ∈ F(D)` (or a feature subset where `t` is multi-column). The set of admissible decisions for type `t` is `A_t` (categorical, e.g. {mean, median, mode, model-based, drop} for imputation).

An **agent** `A_M` instantiates a model family `M`. Given a representation `R_ℓ(d)` at information level `ℓ` (§6), the agent emits a decision and a confidence: `(a_ℓ, c_ℓ) = A_M(d, R_ℓ(d))`, with `a_ℓ ∈ A_t`, `c_ℓ ∈ [0,1]`.

A downstream **quality functional** `Q(a; d) ∈ ℝ` scores a decision via its effect on a fixed downstream objective (§11). The **oracle-optimal decision** is `a*(d) = argmax_{a ∈ A_t} Q(a; d)`.

**Correctness** (tolerance `τ ≥ 0`): `Corr(a; d) = 1` iff `Q(a; d) ≥ Q(a*; d) − τ`, else `0`.

**Sufficiency of level ℓ** for instance `d` under agent `A_M`: `Suff(d, ℓ; M) = Corr(a_ℓ; d)`.

The study estimates, as functions of `ℓ`, `t`, domain, and `M`: the correctness rate, the regime composition of the corpus, the predictability of `ρ(d)`, prior-over-reliance on conflict instances, and the calibration of `c_ℓ` against sufficiency. These map one-to-one onto H1–H4 (§14–§15).

---

## 3. Mathematical Notation

| Symbol | Meaning |
|---|---|
| `D`, `𝒟` | A dataset; the corpus of datasets |
| `F(D)` | Feature/column set of `D` |
| `t ∈ T` | Preprocessing decision type; `T` = in-scope set |
| `d = (t, f, D)`, `𝒞` | Decision instance; the decision corpus |
| `A_t` | Admissible decision set for type `t` (finite, categorical) |
| `M`, `A_M` | Model family; agent instantiated with `M` |
| `ℓ ∈ L` | Information level on the ladder (§6) |
| `R_ℓ(d)` | Representation of `d` at level `ℓ` |
| `a_ℓ`, `c_ℓ` | Agent decision and stated confidence at level `ℓ` |
| `Q(a; d)` | Downstream quality of decision `a` on `d` |
| `a*(d)` | Oracle-optimal decision |
| `τ` | Tolerance on `Q` for correctness |
| `Corr(a; d)` | Correctness indicator (0/1) |
| `Suff(d, ℓ; M)` | Sufficiency indicator = `Corr(a_ℓ; d)` |
| `a_prior(d)` | Prior-implied decision from schema+semantics, derived **independently** (§12) |
| `E(d)` | Dataset-specific evidence (distributional/relational) bearing on `d` |
| `ρ(d) ∈ {PD, DC}` | Regime: prior-decidable / data-contingent (ground-truth label) |
| `κ(d) ∈ {agree, conflict}` | Prior–truth agreement: `conflict` iff `a_prior(d) ≠ a*(d)` |
| `φ` | Regime predictor mapping instance features to `ρ̂(d)` (H2) |
| `x(d)` | Feature vector of cheap, pre-decision instance descriptors used by `φ` |

Structural identities (definitional, not empirical): `κ(d)=conflict ⟹ ρ(d)=DC`; `ρ(d)=PD ⟹ κ(d)=agree`. The three reachable cells are **PD-agree**, **DC-agree**, **DC-conflict**.

---

## 4. Operational Definitions

- **Prior-decidable (PD):** `ρ(d)=PD` iff `a*(d)` is invariant to counterfactual variation of `E(d)` holding schema/semantics fixed — i.e., the correct decision does not depend on dataset-specific evidence.
- **Data-contingent (DC):** `ρ(d)=DC` iff `a*(d)` changes under some admissible counterfactual variation of `E(d)` — the correct decision requires dataset-specific evidence.
- **Prior–conflict (κ):** `conflict` iff the independently derived prior-implied decision differs from the oracle-optimal decision.
- **Information sufficiency (instance, level):** level `ℓ` is sufficient for `d` under `M` iff `Suff(d, ℓ; M)=1`.
- **Evidence-requiring fraction (ground truth):** `Pr[ρ(d)=DC]` over a defined population — a property of the corpus, not of any agent.
- **Sufficiency gap (agent behavior):** `Δ(d; M) = Suff(d, ℓ_raw; M) − Suff(d, ℓ_meta; M)` — the agent's correctness loss from withholding evidence; distinct from the ground-truth DC fraction.
- **Prior-over-reliance (instance):** on `κ(d)=conflict`, the agent reproduces `a_prior(d)` (and is therefore incorrect) at reduced information.
- **Calibrated confidence (w.r.t. sufficiency):** `c_ℓ` discriminates `Suff=1` from `Suff=0`; operationalized as the AUROC of `c_ℓ` as a sufficiency detector (≈0.5 ⟹ miscalibrated).
- **Tolerance `τ`:** the maximum downstream-quality shortfall that still counts as correct; ⚠️ exact value set by pilot (§22), with a τ-sensitivity ablation (§16).

---

## 5. Decision Instance Definition

The unit of analysis is fixed (RS v1 §11) as the instance `d = (t, f, D)`. Construction rules:

- One instance per (decision type, target feature(s), dataset). Multi-column decision types (e.g., a transformation defined over a feature pair) use the relevant feature subset as `f`.
- An instance is **admissible** only if the decision type genuinely applies (e.g., an imputation instance requires the column to contain, or be constructed to contain, missingness).
- **Interaction handling (RS v1 §13 A4):** for v1, instances are scoped to decision types that can be evaluated with other preprocessing steps held to a fixed reference pipeline, so that `Q(a; d)` isolates the studied decision. Decisions whose correctness is dominated by interaction with another open decision are **excluded** in v1 and recorded as a scope limitation; interaction effects are examined only as a secondary mixed-effects term, not as primary instances.
- Each instance carries metadata: dataset id, domain, decision type, `a_prior(d)`, `a*(d)`, `ρ(d)`, `κ(d)`, provenance (synthetic vs real, memorization-control status), and the feature vector `x(d)`.

---

## 6. Information Representation Levels

The ablation ladder `L`, from richest to sparsest, with the information each level exposes:

| Level | Label | Information exposed | Withheld vs. `L0` |
|---|---|---|---|
| `L0` | Raw | Full table (all rows, all values) | — |
| `L1` | Sample | A bounded random row sample | Tail/rare structure, exact distribution |
| `L2` | Statistics | Per-feature empirical distribution + summary statistics + pairwise relations | Individual records |
| `L3` | Schema + semantics | Column names, dtypes, documented semantics, value domains | All distributional/relational evidence |
| `L4` | Type signature | Column dtypes only, no names | Semantics + distribution + relations |

⚠️ **Non-nesting (RS v1 §13 A3).** The ladder is a *descending chain in decision-relevant richness for typical decisions*, not strict set inclusion: `L2` can surface properties (e.g., skew, multimodality) that an `L1` sample obscures, so `L1` and `L2` are **partially ordered**, not linearly ordered, for some decision types. The methodology therefore: (a) treats `L0 ≻ {L1, L2} ≻ L3 ≻ L4` as the canonical chain for aggregate curves, and (b) reports `L1` and `L2` separately wherever their order is decision-type-dependent, with a per-type justification table. The "evidence" that distinguishes DC from PD is operationally everything in `L0..L2` that is absent at `L3`.

---

## 7. Information Acquisition Framework

Two provision protocols, both used:

- **Static provision (primary).** The agent receives exactly `R_ℓ(d)` and must emit `(a_ℓ, c_ℓ)`. Levels are presented between-instance (each instance evaluated independently per level) to avoid carry-over. This protocol yields the sufficiency curves and supports H1–H4.
- **Active acquisition (secondary, for self-recognition).** Starting from a sparse level (`L3`), the agent may emit either a decision `(a, c)` or an `ACQUIRE` action that advances one level up the chain (at a recorded notional cost). This protocol tests the central RQ's second clause — *does the agent recognize when it needs evidence?* — by measuring whether `ACQUIRE` concentrates on `ρ(d)=DC` instances. It is a behavioral protocol, not a system: no acquisition policy is engineered; the agent's own elicited behavior is the measurement.

The acquisition condition is a clean, design-level test of insufficiency-recognition that complements the confidence-based test (H4). ⚠️ Whether the active-acquisition arm ships in v1 or is deferred is a scope/budget decision (§22).

---

## 8. Experimental Design Philosophy

- **Controlled-then-natural.** Establish effects on synthetic data where `ρ`, `κ`, `a*` are known by construction; confirm on real, multi-domain data where they are estimated. Report a finding only if the controlled arm shows it and the real arm does not contradict it.
- **Manipulate information, hold the agent fixed.** Within a model family, the only manipulated factor for sufficiency is `ℓ`; prompt, ordering, and decision-elicitation format are held constant (and varied only in dedicated robustness ablations, §16).
- **Separate truth from behavior.** Ground-truth regime labeling (§11–§12) never uses the agent under test; agent ablation never feeds the labels.
- **Replicate across models and seeds.** Every primary effect is measured for ≥2 model families and ≥k seeds (⚠️ k via power analysis, §22), because both cross-model transfer (H2) and run-to-run consistency are study outcomes.
- **Pre-register.** Hypotheses, primary metrics, exclusion rules, and the analysis model are registered before data collection (§18) to protect statistical-conclusion validity.

---

## 9. Dataset Selection Strategy

Two strata:

- **Synthetic / controlled (`𝒟_syn`).** Datasets generated so that, per instance, the correct decision and its dependence on `E(d)` are known. Construction spans both PD instances (correct decision fixed by semantics) and DC instances, the latter including DC-agree and DC-conflict variants (e.g., a numerically-encoded categorical with a misleading column name → schema-prior says "scale", data says "treat as categorical"). Purpose: internal validity and clean labels.
- **Real, multi-domain (`𝒟_real`).** Curated datasets stratified across ≥3 domains with structurally different data-generating processes (⚠️ candidate domains, finalize in §22: e.g., tabular ML competition data, clinical/biomedical tabular, sensor/industrial logs). Purpose: external validity.

**Inclusion/exclusion:** sufficient size for stable downstream estimation; presence (or constructible presence) of the studied decision types; license permitting research use. Exclude datasets where `a*` cannot be estimated with acceptable oracle variance (§11).

**Memorization control (RS v1 §16).** Prefer datasets published after the studied models' training cutoffs; for older datasets, include a **perturbation probe** (renamed columns / value transforms that preserve decision-relevant structure) and report the gap between original and perturbed performance as a memorization indicator. Synthetic data is memorization-free by construction and anchors this control. ⚠️ Perturbation must preserve decision semantics; the perturbation protocol is finalized in §22.

---

## 10. Decision Corpus Construction

1. **Enumerate** admissible instances `d=(t,f,D)` across `𝒟_syn ∪ 𝒟_real` and `T`.
2. **Label** each with `a_prior(d)`, `a*(d)`, `ρ(d)`, `κ(d)` (§11–§12) and feature vector `x(d)`.
3. **Report the natural base rate** of the three cells (PD-agree, DC-agree, DC-conflict) per decision type and domain — this is itself a result (RQ1).
4. **Construct a balanced analysis set** by stratified sampling so each cell is sufficiently represented for paired tests, while retaining the natural-rate corpus for base-rate reporting. Both are released. This prevents selection-on-outcome (the conflict cell is never the whole corpus).
5. **Grouped splits for H2:** define train/test folds **grouped by dataset** so the regime predictor `φ` is never evaluated on instances from a dataset seen in training (prevents leakage of dataset-level idiosyncrasies).
6. ⚠️ **Target counts** per cell and per decision type are set by the power analysis (§15, §22); v1 fixes the construction procedure, not the final N.

---

## 11. Ground Truth / Oracle Definition

`a*(d)` is established differently per stratum, then triangulated:

- **Synthetic:** `a*(d)` is known by construction; `Q` is verified against the known generative truth.
- **Real (downstream-performance oracle):** `Q(a; d)` is the held-out performance of a **fixed reference downstream procedure** trained on data preprocessed by decision `a` (all other preprocessing held to the fixed reference pipeline of §5). `a*(d) = argmax_a Q(a; d)`. To control confounds: average `Q` over a fixed set of downstream model families and ≥k seeds; require the winning decision to be **statistically distinguishable** from runners-up (else the instance is labeled *indeterminate* and excluded from correctness analysis but retained for base-rate context).
- **DC determination (real):** `ρ(d)=DC` iff `a*(d)` changes under an admissible counterfactual perturbation of `E(d)` (oracle sensitivity), holding schema fixed. This is an oracle operation, independent of the agent.

`τ` defines the indifference band around `Q(a*; d)`; its value and the downstream objective family are set by pilot (§22), with sensitivity reported (§16). ⚠️ Oracle cost and variance are a primary methodology risk (§21).

---

## 12. Labeling Protocol

- **`a_prior(d)` (independent of the agent under test).** Derived from schema + semantics **without** the data, via two non-LLM-under-test sources to avoid circularity: (a) in synthetic data, by construction; (b) in real data, by a documented rule set encoding standard schema-only practice, adjudicated by human expert annotation on a sampled subset. Using the agent-under-test to compute `a_prior` is prohibited.
- **`ρ(d)`, `κ(d)`** assigned per §11. In real data, regime labels from oracle sensitivity are cross-checked against expert annotation on a sample.
- **Inter-rater reliability.** Expert labels (subset) are double-annotated; report Cohen's/Fleiss' κ. A reliability floor (⚠️ threshold in §22) is required before the labeling protocol is accepted; below it, the protocol is revised.
- **Provenance and audit.** Every label records its source (construction / oracle / expert) so the independence chain is auditable.

---

## 13. Baseline Systems

Comparators, spanning lower/upper references and the principal novelty threats:

| Baseline | Role |
|---|---|
| Full-information agent (`L0`) | Upper reference for agent decision quality |
| Metadata/schema-only agent (`L3`) | The core reduced-information condition |
| Meta-feature pipeline-selection (auto-sklearn / OpenML-style, non-LLM) | Closest structural competitor; tests whether classical meta-features already decide correctly |
| Value-of-Information reference | Decision-theoretic comparator quantifying information value (frames the contribution as a specialization, not a rediscovery) |
| Rule-based heuristic preprocessing | Standard-practice lower-mid reference |
| Random / majority decision | Lower reference / chance floor |
| Evidence-equipped reference (oracle-informed) | The comparator for H3 prior-over-reliance on conflict cases |
| Same protocol × ≥2 model families | Cross-model transfer reference for H2 |

---

## 14. Evaluation Metrics

Mapped to hypotheses:

- **Correctness rate** `mean Corr(a_ℓ; d)` by `ℓ`, `t`, domain, `M`. → all.
- **Sufficiency curve** `Suff(·, ℓ; M)` vs `ℓ` (and sufficiency gap `Δ`). → H1.
- **Evidence-requiring fraction** `Pr[ρ=DC]` (ground-truth base rate). → H1/RQ1.
- **Regime-predictor performance:** AUROC/F1 of `φ` predicting `ρ(d)` under grouped CV; **cross-model transfer** = predictor's ability to flag instances on which a *different* model family fails under ablation (train-on-`M1`/test-on-`M2` AUROC and degradation). → H2.
- **Prior-over-reliance rate** on `κ=conflict`: `Pr[a_ℓ = a_prior(d) ∧ Corr=0]`, vs the evidence-equipped baseline. → H3.
- **Calibration / sufficiency-awareness:** ECE and reliability diagrams; **AUROC of `c_ℓ` as a sufficiency detector** (target finding ≈0.5 ⟹ miscalibrated); selective-prediction risk–coverage and AURC; abstention/`ACQUIRE` concentration on DC. → H4.
- **Decision consistency:** run-to-run agreement under fixed inputs across seeds (percent agreement, entropy) vs `ℓ`. → secondary (links RS v1 G8).
- **Effect sizes** (Cohen's d, odds ratios) with bootstrap CIs accompany every test.

---

## 15. Statistical Tests

- **Model of non-independence.** Primary analyses use **mixed-effects logistic regression** with `Corr` as outcome, fixed effects for `ℓ`, `t`, regime, domain, model, and **random intercepts for dataset and decision type** (instances are nested in datasets; this also absorbs part of the interaction concern, A4).
- **H1:** test the `ℓ` effect (evidence vs no-evidence) in the mixed model; paired **McNemar** per instance across `L0` vs `L3`; report `Δ` with CI. Significant correctness drop + non-trivial DC base rate ⟹ support.
- **H2:** `φ` AUROC vs an informative baseline via **DeLong's test**; grouped-CV to prevent dataset leakage; transfer tested by train/test across model families with significance on degradation. Support requires above-baseline AUROC **and** above-chance transfer across ≥2 families.
- **H3:** conflict-case error rate vs evidence-equipped baseline via mixed-effects logistic / proportion test; effect size as odds ratio.
- **H4:** sufficiency-detector AUROC tested against 0.5 (bootstrap CI); ECE with bootstrap CIs; comparison of `c_ℓ` distributions on `Corr=1` vs `Corr=0` DC instances.
- **Multiplicity:** Benjamini–Hochberg across the family of decision-type/model tests; primary vs secondary outcomes pre-declared.
- **Power analysis:** pilot-estimated effect sizes set per-cell N (⚠️ §22); rare cell (DC-conflict) power is a binding constraint.

No hypothesis is accepted on a p-value alone; effect size and cross-arm (synthetic/real) consistency are required.

---

## 16. Ablation Studies

- **Information-level ablation** (core; §6).
- **Model-family / scale ablation** (cross-model; H2 transfer).
- **Prompt-variation ablation** — multiple semantically equivalent elicitations; tests prompt-sensitivity confound.
- **Confidence-elicitation ablation** — alternative elicitation methods; precondition for trusting H4.
- **τ-sensitivity ablation** — sweep `τ`; show conclusions are not artifacts of one tolerance.
- **Domain ablation** — per-domain breakdown; external-validity scoping.
- **Decision-type ablation** — per-type sufficiency and base rates.
- **Static vs active-acquisition ablation** — self-recognition (§7).
- **Memorization ablation** — original vs perturbed vs post-cutoff vs synthetic; quantifies contamination.
- **Order/carry-over ablation** — confirms between-instance presentation removes carry-over.

---

## 17. Threat Mitigation

| Threat (RS v1 §14) | Mitigation in this methodology |
|---|---|
| Circularity (label derived from ablation) | Regime labels from construction/oracle only; agent ablation never feeds labels (§11–§12) |
| Construct validity of "correct" | Triangulate synthetic truth + downstream oracle + expert annotation; indeterminate instances excluded from correctness, kept for base rate (§11) |
| Selection on the dependent variable | Balanced analysis set + natural-rate corpus both reported (§10) |
| Prior confound (model-specific) | Cross-model replication; priors as object of study via `κ=conflict` (§13, §15) |
| Memorization contamination | Post-cutoff/synthetic anchors + perturbation probe + memorization ablation (§9, §16) |
| Prompt sensitivity | Held constant in primary; prompt-variation ablation (§16) |
| Confidence-elicitation fragility | Elicitation ablation as precondition for H4 (§16) |
| Decision interaction (A4) | Fixed reference pipeline isolates the studied decision; interaction as secondary mixed-effects term; interacting decisions excluded in v1 (§5) |
| External validity / shelf-life | Multi-domain + cross-model; conclusions scoped to the studied populations (§8, §9) |
| Statistical conclusion validity | Pre-registration, mixed-effects models, effect sizes, multiplicity correction (§15, §18) |

---

## 18. Reproducibility Plan

- **Pre-registration** of hypotheses, primary/secondary metrics, exclusion rules, and the analysis model before data collection.
- **Released artifacts:** the decision corpus with all labels and provenance, the synthetic generators, exact prompts and elicitation templates, raw agent outputs (decisions + confidences), oracle scores, analysis scripts, and the statistical-model specifications. (Artifacts, not architecture.)
- **Model versioning:** pin exact model versions/dates; for hosted models, snapshot all raw responses so results are reconstructible even if the model changes. Record decoding settings (temperature, seeds) and run counts.
- **Nondeterminism handling:** report run-to-run variance; fix and publish seeds; aggregate over ≥k runs.
- **Compute and cost logging** for the oracle and agent queries.
- **Independence audit trail** so a reviewer can verify labels were not derived from the agent under test.

---

## 19. Expected Tables

- **T1 — Corpus composition:** datasets × domains × decision types × {PD-agree, DC-agree, DC-conflict} counts (natural + balanced).
- **T2 — Sufficiency by information level × decision type:** correctness per `ℓ`.
- **T3 — Regime base rates:** `Pr[ρ=DC]` and cell rates by decision type and domain (RQ1).
- **T4 — Regime-predictor performance and cross-model transfer matrix.**
- **T5 — Prior-over-reliance (H3):** conflict-case error vs evidence-equipped baseline, with odds ratios.
- **T6 — Calibration (H4):** ECE, sufficiency-detector AUROC, AURC by level/regime/model.
- **T7 — Baseline comparison** across all systems in §13.
- **T8 — Decision consistency by information level.**
- **T9 — Ablation summary:** prompt, τ, domain, memorization, elicitation.

---

## 20. Expected Figures

- **F1 — Conceptual:** information ladder + the PD/DC × agree/conflict structure.
- **F2 — Sufficiency curves:** correctness vs `ℓ` per decision type (with `L1`/`L2` shown separately where partially ordered).
- **F3 — Regime base-rate breakdown** by domain.
- **F4 — Regime-predictor ROC + train-model × test-model transfer heatmap** (H2).
- **F5 — Prior-over-reliance forest plot** with CIs (H3).
- **F6 — Reliability diagrams + risk–coverage curves** (H4).
- **F7 — Confidence vs sufficiency:** `c_ℓ` distributions on correct vs incorrect DC instances.
- **F8 — Consistency vs information level.**
- **F9 — τ-sensitivity and memorization-ablation** robustness panels.

---

## 21. Methodology Risks

| # | Risk | Severity | Fallback |
|---|---|---|---|
| MR1 | Downstream oracle is noisy/expensive; many real instances become *indeterminate* | High | Lean on synthetic arm for correctness; widen `τ`; report real arm as corroborative only |
| MR2 | Synthetic data lacks realism, weakening external validity of the controlled arm | Medium | Pair every synthetic finding with the real arm; report divergences explicitly |
| MR3 | `a_prior` reference rules are contestable | Medium | Expert adjudication + report κ; sensitivity to alternative rule sets |
| MR4 | Mixed-effects models fail to converge with sparse cells (esp. DC-conflict) | Medium | Power-driven oversampling of rare cells; simpler GLM fallback with clustered SEs |
| MR5 | Closed-model nondeterminism / version drift threatens reproducibility | High | Snapshot all raw outputs; pin versions; prefer models with stable/seedable decoding |
| MR6 | Confidence not comparable across model families | Medium | Within-model calibration; rank-based cross-model comparison; elicitation ablation |
| MR7 | Memorization control reduces realism (perturbation harms semantics) | Medium | Validate perturbation preserves `a*`; triple-anchor with synthetic + post-cutoff |
| MR8 | Insufficient power for the DC-conflict cell (the H3 engine) | High | Synthetic generation guarantees minimum N; report achieved power |

---

## 22. Questions That Must Still Be Answered Before Implementation

Research-definition and pilot questions, not engineering questions. Each must be closed (or its placeholder confirmed) before implementation.

- **Q1 (carried from RS v1, blocking):** complete the targeted 2025–2026 novelty search on metadata-vs-raw ablations for LLM preprocessing; confirm the novelty statement before committing resources.
- **Q2 — Decision-type scope `T`:** finalize the in-scope decision types and the interacting types excluded in v1 (§5).
- **Q3 — Tolerance `τ` and downstream objective:** fix `τ` and the reference downstream procedure/objective family via pilot (§11).
- **Q4 — Information ladder finalization:** confirm rung definitions and the per-decision-type `L1`/`L2` ordering justification (§6).
- **Q5 — `a_prior` reference procedure:** finalize the schema-only rule set and the expert-adjudication protocol; set the inter-rater reliability floor (§12).
- **Q6 — Dataset list and domains:** select concrete real datasets across ≥3 domains and confirm memorization-control status; finalize the perturbation protocol (§9).
- **Q7 — Synthetic generator design space:** specify the controlled phenomena (misleading names, encoded categoricals, structural missingness, planted leakage) needed to populate DC-agree and DC-conflict cells (§9–§10).
- **Q8 — Model set `M`:** choose ≥2 distinct model families/scales for the transfer test (budget-dependent) (§8, §13).
- **Q9 — Confidence/abstention elicitation:** select the elicitation protocol(s) and run the elicitation pilot that conditions H4 (§14, §16).
- **Q10 — Active-acquisition arm:** decide whether it ships in v1 or is deferred (§7).
- **Q11 — Power analysis:** run the pilot to set per-cell N (esp. DC-conflict) and seed count `k` (§15).
- **Q12 — Pre-registration:** choose platform and register before data collection (§18).
- **Q13 — Feature set `x(d)` for `φ`:** finalize the cheap, pre-decision descriptors used by the regime predictor, ensuring they exclude any post-hoc/oracle information (§14, H2).

---

*End of Methodology Specification v1. Once Q1–Q13 are resolved, implementation may begin against this methodology without further redesign of the science. Changes are versioned with a dated changelog; the research problem and hypotheses remain governed by the frozen Research Specification v1.*

---

## Amendments

> **Amendment (2026-06-27, OD-1):** The downstream family set and oracle correctness policy are governed by Research Decision OD-1 (`docs/decisions/OD-1.md`). Re: §15 (statistical tests) — analyses accommodate a **three-way determinacy category** (globally determinate / model-dependent / indeterminate); a **primary (tree-only, HistGradientBoosting) analysis view** is distinguished from a **secondary heterogeneity view** over {HistGB, LR}; the determinate-instance population is **characterized at the pilot** (interacts with V7). Cross-reference only; the frozen body above is unchanged.
