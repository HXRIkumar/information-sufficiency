# Research Decisions v1

**Project (working name):** AURA — research track
**Resolves:** Q1–Q13, the blocking research decisions from Experiment Specification v1 §R.
**Governed by (frozen):** Research Specification v1, Methodology Specification v1, Experiment Specification v1. This document changes none of the problem, hypotheses, or methodology; it closes the open decisions within them.
**Version:** 1.0
**Date:** 26 June 2026

**Two honesty caveats that bound this document.** (1) Novelty (Q1) and dataset memorization (Q6) cannot be *certified* from here — there is no live literature/web access in this environment, and reliable model knowledge ends January 2026. Those questions are resolved as verifiable protocols and reasoned threat-maps, with the residual verification assigned to a human search. (2) Power figures (Q11) are planning estimates, not pilot-derived; the pilot is the canonical place they are fixed.

## Decision summary and freeze status

| Q | Decision (one line) | Freeze now / Postpone |
|---|---|---|
| Q1 | Reframe novelty to lead with H2/H4; run targeted search before commit | Reframing **freeze**; certification **postpone (blocking)** |
| Q2 | Five column-local decision types in v1; defer interacting/no-ground-truth ones | **Freeze** (pilot pruning allowed) |
| Q3 | τ as a noise-relative statistical-indifference band + sensitivity sweep | Definition **freeze**; parameters **postpone (pilot)** |
| Q4 | Primary levels {L0, L2, L3}; {L1, L4} retained as secondary | **Freeze** |
| Q5 | Prior = schema-only normative rule set + expert adjudication; never model-under-test consensus | Definition **freeze**; rule wording **postpone** |
| Q6 | Synthetic anchor + OpenML backbone + ≥3 post-cutoff domain sets + DSBench/DataSciBench for realism | Principles **freeze**; named list **postpone** |
| Q7 | Yes — synthetic as the primary internal-validity anchor with planted conflict | Role **freeze**; generative params **postpone** |
| Q8 | ≥3 diverse families (1 frontier closed + 2 distinct open-weight); classical baselines included | Structure **freeze**; identities **postpone** |
| Q9 | Verbalized probability (primary) + self-consistency dispersion (mandatory); ablation gates H4 | Approach **freeze**; headline **postpone (pilot)** |
| Q10 | **Defer E5 (active acquisition) to future work** | **Freeze** |
| Q11 | Rarest-cell-driven, 80% power, multiplicity-corrected; planning envelope below | Approach + envelope **freeze**; exact N **postpone (pilot)** |
| Q12 | Pre-register on OSF after pilot; consider a Registered Report | Decision + workflow **freeze**; content **postpone (post-pilot)** |
| Q13 | Oracle-free, pre-decision feature taxonomy (5 families); name–content inconsistency is headline; L3-only ablation | Taxonomy + rules **freeze**; operationalization **postpone** |

---

## Q1 — Novelty Validation

**Decision.** I cannot certify novelty from within this environment. The resolution is twofold: (a) **reframe the novelty statement defensively now** so the contribution survives partial prior art, and (b) **assign a targeted human search** as the blocking gate before any resource commitment. Reframing: lead the contribution with **H2 (predictable, model-transferable regime boundary)** and **H4 (confidence decoupled from information sufficiency)**; treat **H1 (existence of a data-contingent fraction)** as a foundational/confirmatory result rather than the headline.

**Scientific justification.** Empirical-ML novelty is fragile and the nearest space (LLM-for-tabular) moves fast. A claim engineered to be *robust to* a pre-existing metadata-vs-raw ablation is safer than one that bets on full novelty. The predictability-and-transfer claim and the information-sufficiency framing of calibration are the least likely components to have been pre-empted, because they require the specific instance-level, cross-model design this program defines.

**Evidence from literature.** Nearest neighbors to differentiate against (search targets): Value of Information / optimal experimental design (decision theory); meta-learning with dataset meta-features (auto-sklearn, OpenML); LLM-on-tabular and LLM-for-data-cleaning work 2024–2026 (**highest risk**); selective prediction / calibration / abstention. Suggested queries for the human search: "metadata vs raw data ablation LLM data preprocessing/cleaning", "information sufficiency LLM tabular decisions", "when do LLMs need data vs schema preprocessing", "predict data-contingent preprocessing decision", "LLM agent over-reliance on priors tabular".

**Trade-offs.** Leading with H2/H4 slightly de-emphasizes the intuitive H1 narrative, but makes the paper substantially more rejection-resistant.

**Risks.** If a 2025–2026 paper already shows a predictable prior/data boundary *for LLM preprocessing specifically*, the contribution shrinks to miscalibration + cross-model transfer; if even that exists, reformulation is required. This is the single largest unquantifiable risk in the program.

**Final recommendation.** Run the targeted search first; adopt the H2/H4-led framing regardless of outcome; only commit compute once the search confirms the exact ablation is not already published.

**Freeze or postpone.** Reframing: **freeze now.** Novelty certification: **postpone — blocking**, owned by the human search, not resolvable here.

---

## Q2 — Decision Type Scope

**Decision.** Include five **column-local, separable** decision types in v1: (1) missing-value imputation strategy; (2) categorical encoding (incl. numerically-encoded categoricals); (3) outlier handling; (4) numeric transformation/scaling; (5) type inference / "treat-as". Exclude in v1: feature selection, feature construction/engineering, leakage-prevention/split design, dimensionality reduction, class-imbalance resampling, and modality-specific (text/time-series) preprocessing.

**Scientific justification.** The five included types are column-local with small, categorical decision spaces — which makes correctness scoring tractable and lets the regime/conflict construction be clean. They span clearly prior-decidable and clearly data-contingent instances (e.g., skew-dependent transforms, encoded-categorical encoding). The excluded types violate the separability assumption (Methodology §5; RS v1 A4) or lack a tractable, non-circular ground truth (feature engineering, resampling interact strongly with the downstream model/metric).

**Evidence from literature.** These five are the canonical per-column operations in established AutoML pipelines (auto-sklearn, TPOT-style systems); encoding of numerically-coded categoricals and skew-dependent transformations are textbook data-contingent decisions.

**Trade-offs.** Narrow scope buys clean isolation and credible ground truth at the cost of coverage; a reviewer may ask "why not feature engineering?" — answered by separability and ground-truth tractability.

**Risks.** Residual interaction (e.g., a column that is both categorical and missing couples encoding × imputation). Mitigated by the fixed reference pipeline and by excluding doubly-entangled instances (or modeling interaction as a secondary mixed-effects term only).

**Final recommendation.** Adopt the five; document the exclusions as scoped future work with the stated reasons.

**Freeze or postpone.** **Freeze now**, with permission to prune a type after the E0 pilot if it yields too few conflict instances.

---

## Q3 — Oracle Tolerance (τ)

**Decision.** Define τ as a **noise-relative statistical-indifference band**, not a fixed absolute number: a decision is *correct* if its downstream performance is not statistically distinguishable from `a*`'s, given oracle seed variance. Accompany with a **τ-sensitivity sweep** (E6). In synthetic data, where truth is exact, τ ≈ 0.

**Scientific justification.** A fixed absolute τ is arbitrary across datasets and metrics. Anchoring τ to the oracle's own noise floor (the CI of the performance gap) prevents counting measurement noise as decision error and travels across heterogeneous datasets. This makes τ effectively adaptive while remaining principled.

**Evidence from literature.** Standard benchmark comparison tests for statistically significant performance differences over seeds; equivalence/indifference testing in statistics underwrites the band concept.

**Trade-offs.** A noise-relative band varies per instance and is harder to communicate than a single number, but it is far more defensible. The sweep restores interpretability by showing conclusions hold across band widths.

**Risks.** High oracle variance widens the band and collapses discrimination (many decisions become "equivalently correct"), linked to MR1. Mitigated by the synthetic arm (exact τ) and by reporting the sweep.

**Final recommendation.** Statistical-indifference band as primary correctness rule + τ-sensitivity sweep; exact correctness in synthetic.

**Freeze or postpone.** Definition **freeze now**; the band's numeric parameters (significance level, minimum meaningful effect) **postpone** to the E0/pilot oracle-variance estimate.

---

## Q4 — Information Ladder

**Decision.** Keep the ladder but designate **{L0 raw, L2 statistics, L3 schema+semantics}** as the **primary** contrast and retain **{L1 sample, L4 type-only}** as **secondary** probes. The core scientific contrast — evidence present (L0/L2) vs evidence withheld (L3) — is carried by the primary three.

**Scientific justification.** H1–H4 turn on "distributional evidence vs none," which the three primary levels separate cleanly. Fewer primary conditions reduce the multiplicity burden and keep sufficiency curves interpretable and well-powered. L1 answers the secondary sample-vs-statistics (partial-order) question; L4 isolates the contribution of semantic column names — directly relevant to the misleading-name conflict cases.

**Evidence from literature.** Ablations benefit from a small number of well-separated conditions; the L1/L2 non-nesting concern (a sample can hide what summary statistics reveal) is a known representational subtlety (Methodology §6).

**Trade-offs.** Fewer primary levels yield a coarser curve but more power per comparison; retaining L1/L4 as secondary preserves the mechanistic story without diluting the primary tests.

**Risks.** Demoting L1 could miss a "sample suffices, statistics don't" effect — mitigated by keeping L1 as a secondary probe.

**Final recommendation.** Primary {L0, L2, L3}; secondary {L1, L4}; report L4 specifically for the semantic-name contribution.

**Freeze or postpone.** **Freeze now**; allow L1/L4 to be dropped from the final paper if the pilot shows them uninformative.

---

## Q5 — Prior Reference Definition

**Decision.** Define `a_prior(d)` as the **schema-only normative decision**: the decision implied by documented best-practice heuristics given column name, dtype, and value domain *without the data*, **adjudicated by human experts** with inter-rater reliability gating. In synthetic data, `a_prior` is known by construction. **Model-under-test consensus is prohibited as the prior.**

**Scientific justification.** The prior must be independent of the agents being tested or H3 becomes circular (Methodology §12). Using the models' own consensus would conflate "prior" with "what these models do," collapsing the very effect H3 measures. A documented-rule + expert reference is independent and externally legitimate.

**Evidence from literature.** Standard preprocessing heuristics (e.g., median imputation for skewed numerics, one-hot for low-cardinality nominal, treat-as-categorical for low-cardinality integer codes) are documented in ML texts and encoded as AutoML defaults; κ-gated expert annotation is standard dataset-construction practice.

**Trade-offs.** Rule + expert is labor-intensive and the rules are contestable (MR3); model consensus would be cheap but invalid. An alternative-rule-set sensitivity check offsets contestability.

**Risks.** A contested `a_prior` weakens H3. Mitigated by the κ floor and an alternative-ruleset sensitivity analysis. An *auxiliary* held-out-model (not under test) consensus may be reported **descriptively** but never as the ground-truth prior.

**Final recommendation.** Rule-based normative prior + expert adjudication + κ gating; synthetic by construction; model-under-test consensus forbidden.

**Freeze or postpone.** Definition and the consensus prohibition **freeze now**; final rule-set wording **postpone** to the E0 expert-annotation pilot.

---

## Q6 — Dataset Selection

**Decision (a verifiable portfolio + controlling principle, not a certified list).** Use four sources: (1) a **synthetic generator** (Q7) as the memorization-free anchor; (2) an **OpenML curated tabular suite** as the realism backbone; (3) **≥3 domain-stratified real datasets** preferentially published **after model training cutoffs**; (4) **DSBench / DataSciBench** for realistic data-science context. Controlling principle: treat every pre-cutoff public dataset as memorization-suspect and admit it only with perturbation probes and synthetic cross-checks.

**Scientific justification.** Internal validity comes from synthetic (exact truth, exact regime); external validity from real, structurally diverse domains. The portfolio spans the five decision types and the three regime cells. Because specific datasets' presence in training corpora cannot be verified here, the **perturbation probe + synthetic anchor is the actual memorization control**, not any claim about a particular dataset.

| Source | Why it belongs | Decision types exercised | Weaknesses | Memorization risk |
|---|---|---|---|---|
| Synthetic generator | Memorization-free anchor; populates rare DC-conflict cell | All five, with planted conflict | Realism gap | None (by construction) |
| OpenML curated suite | Broad multi-domain realism, documented metadata | Imputation, encoding, scaling, type, outliers | Heterogeneous quality; some toy sets | High (widely scraped) → perturbation probes required |
| ≥3 post-cutoff domain sets (e.g., clinical, sensor/industrial, competition tabular) | External validity across data-generating processes | Clinical → missingness/encoding; sensor → outliers/skew/scaling | Access/licensing; labeling needs domain expertise | Lower if genuinely post-cutoff; verify |
| DSBench / DataSciBench | Realistic tasks/prompts surfacing decisions in context | Full preprocessing in realistic context | Task-completion oriented; no per-decision ground truth (our oracle supplies it) | Medium–high (public, recent) → perturbation + cross-check |

**Evidence from literature.** OpenML and its curated suites are the standard tabular meta-learning substrate; DSBench/DataSciBench are the data-science-agent benchmarks identified in the project's own competitor analysis.

**Trade-offs.** Public realism (OpenML, DSBench) maximizes coverage but carries the highest memorization risk; post-cutoff domain data lowers risk but costs access and expertise.

**Risks.** Unverifiable memorization of specific datasets; mitigated structurally (perturbation + synthetic), not by trusting any dataset's "freshness."

**Final recommendation.** Synthetic anchor + OpenML backbone + ≥3 post-cutoff domain sets + DSBench/DataSciBench for realism; perturbation probes mandatory on all pre-cutoff data.

**Freeze or postpone.** Selection principles and source portfolio **freeze now**; the **final named dataset list postpone** to a curation pilot that verifies post-cutoff status, licensing, and decision-type coverage.

---

## Q7 — Synthetic Dataset Generator

**Decision.** **Yes — synthetic is the primary internal-validity anchor.** Required characteristics: parametric control of column types and distributions; planted ground truth for `a*`; explicit instantiation of all three cells (PD-agree, DC-agree, DC-conflict); deliberate "misleading semantics" manipulations (numerically-encoded categoricals with deceptive names; columns whose correct treatment depends on skew, multimodality, or missingness mechanism); known `E(d)` so PD-vs-DC is exact; tunable difficulty and conflict strength. It complements real data by guaranteeing clean labels and a powered DC-conflict cell; real data supplies external validity.

**Scientific justification.** The DC-conflict cell is the engine of H3 and the rarest in real data (MR8); synthetic guarantees its population and exactness, and is memorization-free (controls the central confound). The two-arm rule (report only where synthetic and real agree) keeps synthetic from producing artifacts.

**Evidence from literature.** Planted-structure synthetic benchmarks are standard for mechanistic/causal claims; "isolate on synthetic, confirm on real" is established methodology.

**Trade-offs.** Realism gap (MR2); mitigated by matching synthetic summary statistics to real-data distributions and by mandatory real-arm corroboration.

**Risks.** Over-reliance making findings look artificial; mitigated by the two-arm rule and by reporting synthetic/real divergences explicitly.

**Final recommendation.** Include synthetic as the anchor with the manipulations above; require real-arm corroboration for every headline claim.

**Freeze or postpone.** Role and required manipulations **freeze now**; exact generative parameters/distributions **postpone** to pilot calibration against real-data statistics.

---

## Q8 — Model Families

**Decision.** Evaluate **≥3 diverse LLM families**: one **frontier closed** family, and **two distinct open-weight lineages** (different base models, not two sizes of one), with an optional smaller-scale variant for a scale contrast. **Include classical ML baselines** — meta-feature/AutoML pipeline selection (auto-sklearn-style), rule-based heuristics, a Value-of-Information reference, and a random/majority floor — as comparators, not as "model families." Select the strongest current model in each category at run time and pin exact versions.

**Scientific justification.** H2's transfer claim requires **lineage diversity**, not checkpoints of one base; ≥3 families make transfer credible. Open-weight models are seedable and snapshot-able, directly mitigating reproducibility/version-drift risk (MR5). Classical baselines are essential to the novelty positioning (Q1): they test whether classical meta-feature selection already resolves the regime, which is the closest structural competitor.

**Evidence from literature.** Cross-model generalization claims require diverse families; auto-sklearn/OpenML meta-features are the canonical classical comparator; VoI is the decision-theoretic reference.

**Trade-offs.** More families = more compute (Q11); closed models = reproducibility risk (mitigated by output snapshotting); open models may underperform but are better for control.

**Risks.** Model deprecation/version drift (MR5) — pin versions, snapshot raw outputs; budget pressure.

**Final recommendation.** 3 families (1 closed frontier + 2 distinct open-weight lineages) + optional scale variant; classical baselines included; specific identities chosen at run time.

**Freeze or postpone.** Category structure (≥3 diverse families incl. open-weight; classical baselines in) **freeze now**; specific model identities **postpone** to a run-time/budget decision (and because newer models may exist post-cutoff).

---

## Q9 — Confidence Elicitation

**Decision.** Use **multi-method elicitation** with the **E6 elicitation ablation gating the H4 conclusion**. Primary signal: **verbalized numeric probability** (confidence in [0,1]). Mandatory secondary: **self-consistency dispersion** (sample multiple decisions per instance; use agreement/entropy as a behavior-grounded confidence). Optional: a discrete verbal/Likert scale mapped to numeric.

**Scientific justification.** H4 asks whether confidence tracks information sufficiency. Self-consistency provides a confidence signal grounded in *behavior* rather than introspection, which is the more defensible measure given that LLM verbalized confidence is often miscalibrated/overconfident. Carrying both lets the H4 finding be shown robust (or not) to elicitation method — which Experiment Spec E4 requires before the H4 verdict is trusted.

**Evidence from literature.** Verbalized/elicited confidence and self-consistency are both established LLM uncertainty-estimation methods; verbalized confidence is documented as frequently miscalibrated, motivating triangulation; ECE, reliability diagrams, and selective prediction are standard calibration tools.

**Trade-offs.** Self-consistency multiplies inference cost (k samples → Q11); Likert adds mapping ambiguity. Verbalized probability is cheap but fragile.

**Risks.** Elicitation fragility / cross-family incomparability (MR6); mitigated by the elicitation ablation (the precondition for H4) and rank-based cross-model comparison.

**Final recommendation.** Verbalized probability (primary) + self-consistency (mandatory secondary); H4 reported with ECE + reliability diagrams + sufficiency-detector AUROC; the elicitation ablation gates the conclusion.

**Freeze or postpone.** Multi-method approach and ablation-gating **freeze now**; which signal is the *headline* **postpone** to the elicitation pilot (whichever is stable and comparable across families).

---

## Q10 — Active Information Acquisition (E5)

**Decision (strong).** **Defer E5 to future work.** Keep it out of the v1 confirmatory core.

**Scientific justification.** E5 is the only experiment not tied to a primary hypothesis — it supports the central RQ's "recognize" clause, which v1 already answers through **H4's confidence analysis**. Adding a behavioral acquisition channel is a cost multiplier, introduces strong prompt/format-sensitivity confounds (acquisition behavior is notoriously prompt-dependent), and risks degenerate always/never behavior yielding no signal. Including it widens reviewer surface area at exactly the point where the program should converge, without strengthening the load-bearing H2.

**Evidence from literature.** Agent action-selection under prompting is known to be highly format-sensitive; behavioral elicitation of "ask for more info" is unstable, supporting deferral until the core lands.

**Trade-offs.** Deferring loses a clean behavioral test of self-recognition (acquisition-targets-DC is a compelling story) — but it is a strong standalone follow-up.

**Risks.** Of keeping it: scope creep, budget, degeneracy, prompt confound. Of dropping it: a reviewer may want behavioral (not just confidence) evidence of recognition — mitigated by explicit framing as future work plus the H4 result.

**Final recommendation.** **Defer.** v1 answers self-recognition via H4; revisit E5 as a v2 extension once v1's core is established.

**Freeze or postpone.** **Freeze now** (this closes Methodology Q10).

---

## Q11 — Power Analysis

**Decision (planning envelope; pilot fixes exact values).** Drive sample size by the **rarest cell (DC-conflict)** at **80% power** with multiplicity correction, targeting a moderate effect (≈10–15 pp correctness drop, or OR ≈ 1.5–2).

- **Minimum datasets:** real arm ≈ **30–50** datasets across ≥3 domains (≥10/domain), so the dataset random-effect is estimable (≥~30 clusters rule of thumb); synthetic datasets effectively unbounded.
- **Minimum decision instances:** order **2,000–5,000** total, with **≥300–500 per primary cell per decision type** to power paired tests and to train/evaluate the regime predictor φ (a learned predictor needs hundreds–thousands of labeled instances); synthetic generation supplies the DC-conflict cell to target.
- **Repetitions per instance/condition:** **≥3–5** decision elicitations (and **≥5–10** samples where self-consistency is used).
- **Random seeds (oracle downstream):** **≥5–10** downstream seeds per decision to estimate `Q` variance and the τ band.
- **Compute budget (structure, not a figure):** LLM cost ≈ `instances × levels × models × repetitions`; oracle cost ≈ `instances × |A_t| × downstream-seeds × downstream-model-families`. The **oracle (downstream training) likely dominates**, so recommend a fast, small downstream model family to control cost. The absolute budget must be costed once Q3 (τ/oracle) and Q8 (models) are fixed.

**Scientific justification.** The binding constraint is detecting H3 in the rare DC-conflict cell and fitting a transferable φ (H2); both need adequate per-cell N. Enough datasets are needed for stable random effects in the mixed model (Methodology §15).

**Evidence from literature.** Mixed-effects power is governed by the number of level-2 units (datasets); ML predictors need hundreds–thousands of labeled examples for stable estimates; self-consistency needs multiple samples.

**Trade-offs.** More instances/seeds buy power but cost; the DC-conflict cell and the oracle dominate both.

**Risks.** Underpowered rare cell (MR8); oracle compute blow-up (MR1). Mitigated by synthetic guaranteeing the rare cell and by a cheap downstream oracle.

**Final recommendation.** Run a formal pilot to estimate effect sizes, then set N from the rarest-cell power requirement; use the envelope above as the starting point.

**Freeze or postpone.** Approach (rarest-cell-driven, 80% power, multiplicity-corrected) and the planning envelope **freeze now**; exact N, seeds, and budget **postpone** to the pilot.

---

## Q12 — Pre-registration

**Decision.** **Yes, pre-register.** Platform: **OSF** (richer materials, embargo options); AsPredicted as a lighter alternative. Workflow: run an **exploratory pilot (unregistered)** to fix τ, N, and effect sizes → **pre-register the confirmatory study on OSF** (hypotheses with directional predictions and refutation criteria, primary vs secondary metrics, exclusion rule for indeterminate instances, the mixed-effects analysis specification, multiplicity correction, stopping rule) → run the main study. **Consider submitting as a Registered Report** to a venue that offers in-principle acceptance.

**Scientific justification.** The program explicitly treats refutation as publishable (RS v1 §15); pre-registration — and especially a Registered Report — protects that against publication bias and protects statistical-conclusion validity against p-hacking across the many decision-type/model comparisons (Methodology §15). It is tightly aligned with the program's epistemic stance.

**Evidence from literature.** Pre-registration and Registered Reports are established confirmatory-research practices; OSF and AsPredicted are standard registries.

**Trade-offs.** Upfront rigor cost and reduced post-hoc flexibility; Registered Reports add a review stage before data collection but yield in-principle acceptance.

**Risks.** Over-rigid registration invalidated by pilot-driven design changes — mitigated by registering *after* the pilot.

**Final recommendation.** Pilot (exploratory) → OSF pre-registration of the confirmatory study → consider a Registered Report; register the analysis model and refutation criteria explicitly.

**Freeze or postpone.** Decision and workflow **freeze now**; registration content **postpone** (necessarily) to post-pilot.

---

## Q13 — Predictor Feature Set (φ, for H2)

**Decision.** Define φ's inputs as **oracle-free, pre-decision** features (no `a*`, no agent outcome), computable up to L2 cheap statistics, organized into five families. Run an **L3-only ablation** (schema + semantic, no statistics) to test whether even schema-level features predict regime — a stronger result if they do. Maintain two variants: a **model-independent regime predictor** (predicts ground-truth `ρ`; excludes any agent signal) and an **agent-specific failure predictor** (may use agent uncertainty signals).

**Schema features.** dtype; storage-vs-declared type mismatch flag; cardinality and cardinality ratio; low-cardinality-integer ("encoded categorical candidate") flag; missing-value rate; table width/length; target presence/relation; the decision type itself.

**Statistical metadata (cheap, L2).** numeric: mean, median, std, skewness, kurtosis, range, IQR, coefficient of variation, fraction zeros/negatives, modality indicator (histogram-peak / dip-test); normality-test statistic; categorical: category-distribution entropy, dominant-category share, rare-category count; outlier fraction beyond k·IQR / z-threshold; pairwise: max correlation with other columns, cheap mutual information with target, duplicate-column flag; missingness-mechanism hint (correlation of missingness with other columns).

**Semantic features.** column-name semantic type (e.g., age/zip/id/code) via name embedding or rules; **name–content consistency signal** (does the name imply a type the content contradicts? — the headline, conflict-relevant feature); presence of documented semantics/units; identifier/key-like-name detection.

**Complexity indicators.** dataset size (rows × cols); feature-type heterogeneity; decision-space size `|A_t|`; interaction-proneness flag (column in multiple pending decisions); domain; overall missingness / mixed-type prevalence as DGP-complexity proxies.

**Uncertainty indicators.** estimation-variance of the cheap statistics (e.g., CI width of skew given non-missing N — sparse columns have uncertain stats → metadata more likely insufficient); bootstrap stability of the cheap-level heuristic decision; ambiguity score (number of decisions consistent with the metadata). *Agent-specific variant only:* self-consistency dispersion of the agent's L3 decision (excluded from the model-independent regime predictor to avoid agent leakage).

**Scientific justification.** Features are cheap, pre-decision, and oracle-free, satisfying the "predict in advance" intent and the E2 leakage threat. The **name–content inconsistency** feature is what theoretically distinguishes this from classical meta-features (which ignore semantic deception) and is expected to carry the conflict-detection signal. The uncertainty-of-cheap-statistics features operationalize "the metadata itself signals it is insufficient."

**Evidence from literature.** The schema/statistical/complexity families are the established AutoML/OpenML meta-feature set; the uncertainty indicators draw on calibration/uncertainty work; the semantic-deception feature is the novel differentiator from classical meta-learning.

**Trade-offs.** Richer features (incl. L2 stats) improve prediction but make "predict from cheap metadata" less minimal — the L3-only ablation addresses this directly.

**Risks.** Leakage if any oracle/agent-outcome feature enters (→ strict oracle-free rule + grouped CV); semantic-name features may not transfer across domains/languages (→ report transfer, scope honestly).

**Final recommendation.** Adopt the five-family taxonomy with the oracle-free / no-agent-leakage rule, the L3-only ablation, and the model-independent vs agent-specific variant split; treat name–content inconsistency as the headline feature.

**Freeze or postpone.** Taxonomy, the leakage rule, the L3-only ablation, and the variant split **freeze now**; the exact operationalization of each feature (which normality test, embedding choice, thresholds) **postpone** to pilot.

---

## What remains blocking after this document

- **Q1 novelty search** — the only hard blocker; must complete before compute commitment. Nothing below depends on it being *favorable*, only on it being *done* (the H2/H4-led framing is robust to partial prior art).
- **The pilot** — fixes the postponed quantities (τ parameters, N/seeds/budget, headline confidence signal, feature operationalization) and produces the effect sizes the OSF registration will lock.

With Q2, Q4, Q5 (definition), Q7 (role), Q8 (structure), Q10, and Q13 (taxonomy) frozen here, the design is stable enough that the pilot can be run immediately after the Q1 search returns.

---

*End of Research Decisions v1. Frozen decisions enter the project's decision log; postponed items are resolved by the pilot and recorded in a dated changelog. The research problem, hypotheses, and methodology remain governed by RS v1, Methodology v1, and Experiment Spec v1.*

---

## Changelog / Versioned amendments

- **2026-06-27 — OD-1 frozen** (`docs/decisions/OD-1.md`). Governs the oracle's
  **downstream model-family set and correctness policy**: HistGradientBoosting
  (primary) + L2-regularized Logistic Regression in a fixed declared harness
  (secondary); RandomForest demoted to an optional robustness probe; correctness is
  family-relative with a three-way determinacy taxonomy (globally determinate /
  model-dependent / indeterminate). OD-1 **resolves Q-4B-5 and Q-4B-6** and
  **supersedes the prior downstream-family choice** (HistGB + RandomForest, recorded
  in Oracle Design v1 §5 and tracked in `docs/questions.md` Q-4B-3).
  - **Scope note (no change to Q8):** OD-1 concerns the **downstream oracle 𝔇** only.
    It does **not** alter Research Decision **Q8 ("Model Families")**, which is the
    **agent LLM model set M** (frontier closed + open-weight lineages + classical
    baselines) for the H2 transfer test — that decision stands unchanged. The shared
    "Q8" string is a naming collision logged as `docs/questions.md` Q-DOC-1 for the
    lead to confirm/renumber.
