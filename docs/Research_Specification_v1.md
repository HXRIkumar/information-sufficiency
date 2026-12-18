# Research Specification v1

**Working title:** Information Sufficiency in Autonomous Preprocessing — Characterizing the Prior-Decidable / Data-Contingent Boundary for LLM Agents
**Project (working name):** AURA — research track
**Version:** 1.0 (frozen scope; supersedes prior direction documents)
**Date:** 26 June 2026
**Status:** Source of truth for the research problem. **Methodology, experimental design, architecture, and implementation are deliberately out of scope** for this version and will be specified separately only after the open questions in §17 are closed.

**Reading note.** Claims are graded for support: **Supported** (consistent with reviewed literature), **Partially supported** (plausible, partial evidence), **Unsupported** (assumed, not yet evidenced). Unsupported items are flagged ⚠️ and must be resolved before they are relied upon. This document does not overclaim novelty; where a concept pre-exists, it is named and the specific delta is stated.

---

## 1. Executive Summary

Autonomous agents increasingly make tabular data-preprocessing decisions (imputation, encoding, outlier handling, type inference, feature transformation). It is not currently known how much *dataset-specific* information such decisions actually require, nor whether an agent can recognize when it lacks that information. This matters because an agent that decides confidently from priors alone, when the data would have contradicted those priors, fails silently — and silent failure is the condition under which autonomy is unsafe.

This research treats a preprocessing **decision instance** as the unit of analysis and asks what determines whether that instance is *prior-decidable* (correctly resolvable from schema, column semantics, and model priors) or *data-contingent* (requires distributional or relational evidence). The central claim under test is that the data-contingent subset is (a) non-trivial in size, (b) predictable in advance from measurable dataset and decision features, (c) transferable across model families, and (d) a blind spot for current agents, whose stated confidence does not track whether they had sufficient information.

The intended contribution is primarily empirical, with a modest theoretical frame: a decision-relative operationalization of information sufficiency (a specialization of Value of Information), a controlled instance-level benchmark with *independently* labeled regimes, sufficiency curves under information ablation, and evidence on the predictability of the boundary and the (mis)calibration of agent confidence relative to it.

---

## 2. Problem Statement

**Research Problem.** Autonomous systems make preprocessing decisions, but the field lacks a characterization of the *information requirement* of those decisions and lacks evidence on whether agents detect their own information shortfall. Existing work measures whether autonomous preprocessing *works* (task performance); it does not establish *how much dataset-specific evidence each decision needs* or *whether agents know when they are operating without it*. Consequently, there is no principled basis for deciding when a preprocessing decision can be delegated to an agent operating on reduced information, and no way to anticipate confident, silent error.

The problem is scientific, not engineering: the deliverable is knowledge about the information structure of preprocessing decisions and about agent behavior at the information boundary, not a tool that makes better decisions.

---

## 3. Research Gap

Synthesized from the reviewed literature (see §8 for positioning):

- The information *requirement* of autonomous preprocessing decisions has not been characterized. Decision-theoretic Value of Information formalizes the value of information for prediction, but not for preprocessing decisions made by LLM agents. **Supported.**
- Meta-learning for pipeline selection *uses* dataset meta-features to choose pipelines and reports downstream performance, but never asks whether metadata is *sufficient* nor when raw data is *necessary*. It also predates agents that carry strong parametric priors. **Supported.**
- LLM-for-tabular and LLM-for-data-cleaning work measures task accuracy; it does not separate prior-driven correctness from evidence-driven correctness, and does not tie agent confidence to information sufficiency. **Partially supported** — the recency of this space is a live novelty threat (§16, §17).
- Selective prediction / calibration / abstention is well studied for predictive models, but not as a function of *information sufficiency* for preprocessing decisions specifically. **Supported.**

The gap, stated precisely: no prior work establishes a **predictable, model-transferable boundary** between prior-decidable and data-contingent preprocessing decisions, or demonstrates that agents are **blind to which side of that boundary they are on**.

---

## 4. Research Questions

**RQ (central).** For autonomous preprocessing decisions on tabular data, what determines whether a *decision instance* requires dataset-specific distributional or relational evidence to be made correctly — and do current autonomous agents (a) make these decisions correctly when denied that evidence, and (b) signal, through calibrated confidence or abstention, when they cannot?

Sub-questions:

- **RQ1.** What fraction of preprocessing decision instances are data-contingent rather than prior-decidable, on a corpus that is *not* selected on the outcome?
- **RQ2.** Is regime membership (prior-decidable vs data-contingent) predictable in advance from measurable dataset and decision features, and does that predictor transfer across model families?
- **RQ3.** On instances where priors and data conflict, do agents follow priors and err, relative to an evidence-equipped baseline?
- **RQ4.** Does agent confidence (or abstention behavior) track information sufficiency — are agents appropriately less confident on data-contingent instances they get wrong?

---

## 5. Hypotheses

All hypotheses are falsifiable and stated with the result that would refute them.

- **H1 — Existence / magnitude.** A non-trivial fraction of preprocessing decision instances are data-contingent: decision correctness drops significantly when distributional/relational evidence is withheld, beyond what schema + priors support. *Refuted if* withholding evidence produces no significant correctness drop on a balanced corpus.
- **H2 — Predictability (load-bearing).** Regime membership is predictable from measurable dataset/decision features above an informative baseline, and the predictor transfers across model families above chance. *Refuted if* no feature-based predictor beats baseline, or if a predictor fits within one model family but does not transfer. **This hypothesis carries the durability of the paper.**
- **H3 — Prior over-reliance.** On prior–data conflict instances, agents follow priors and err at rates significantly above an evidence-equipped baseline. *Refuted if* conflict-case error rates match the evidence-equipped baseline.
- **H4 — Miscalibration of information need.** Agent confidence does not track information sufficiency: confidence does not reliably separate correct from incorrect decisions on data-contingent instances. *Refuted if* confidence cleanly separates sufficient from insufficient-information cases.

⚠️ **Unsupported pending data:** the *direction* of H1–H4 (i.e., that they will confirm) is a prediction, not a finding. The specification does not assume confirmation; §15 treats refutation as a publishable outcome for some hypotheses.

---

## 6. Scientific Contributions

1. **A decision-relative definition of information sufficiency for preprocessing.** A representation R is *sufficient* for a decision instance d if the agent's decision under R equals the decision under full data, within a tolerance τ on a specified downstream objective. Framed explicitly as a specialization of Value of Information to the autonomous-preprocessing setting (not a new theory). **Theoretical, modest.**
2. **A controlled, instance-level benchmark** of preprocessing decision instances with *independently* assigned regime labels (not derived from the ablation measurement), spanning agree-cases and conflict-cases in a known ratio. **Empirical.**
3. **Sufficiency curves and the evidence-requiring fraction** per decision type under an information-ablation ladder, plus the **predictability result** for regime membership and its cross-model transfer. **Empirical.**
4. **The confident-failure result:** evidence that agents over-rely on priors on conflict instances and that confidence does not track information sufficiency. **Empirical.**

The center of gravity is empirical (contributions 2–4). The theoretical contribution (1) is intentionally limited to avoid overclaiming.

---

## 7. Novelty Statement

**What is *not* claimed as novel:** the concept of information value (Value of Information, optimal experimental design); the use of metadata/meta-features to drive decisions (meta-learning, auto-sklearn, OpenML); calibration, selective prediction, and abstention as concepts; the observation that aggregate statistics or schema can inform preprocessing.

**What is claimed as novel:** the characterization of preprocessing **decision instances** along a prior-decidable / data-contingent boundary; the demonstration (or refutation) that this boundary is **predictable in advance and model-transferable**; and the demonstration that agent confidence is **decoupled from information sufficiency** at this boundary. The novelty is in the *combination of object (preprocessing decisions by LLM agents), the predictability claim, and the information-sufficiency framing of calibration* — not in any single underlying concept.

⚠️ **Unsupported / at risk:** the assumption that no 2025–2026 paper has already run a metadata-vs-raw-data ablation for LLM preprocessing and characterized this boundary. This must be confirmed by targeted search (§17, Q2) before the novelty statement is final.

---

## 8. Positioning Against Existing Literature

| Adjacent area | What it establishes | What it does *not* do (the delta) | Role in this project |
|---|---|---|---|
| Value of Information / optimal experimental design | Formalizes the value of acquiring information for a decision | Not specialized to preprocessing decisions or LLM agents; no empirical regime taxonomy | Theoretical anchor + baseline; must cite and differentiate |
| Meta-learning / dataset meta-features (auto-sklearn, OpenML) | Uses metadata to select pipelines; reports task performance | Never asks if metadata is *sufficient* or when raw data is *necessary*; predates prior-carrying agents | Closest structural competitor; baseline |
| LLM-for-tabular / LLM-for-data-cleaning (2024–2026) | Measures task accuracy of LLM agents on tabular tasks | Does not separate prior- vs evidence-driven correctness; no sufficiency framing | ⚠️ Highest novelty risk; verify recency (§17) |
| Selective prediction / calibration / abstention | Confidence, ECE, abstention for predictive models | Not tied to information sufficiency for preprocessing decisions | Methodological grounding for H4 |
| Automated data-quality / leakage detection | Detects specific data issues (e.g., leakage) | Tool-oriented; no general sufficiency characterization | Overlap on conflict cases; differentiate scope |

Positioning principle: the paper solves a problem these areas *expose but do not characterize* — it does not compete head-on with any of them.

---

## 9. Theoretical Contribution

Deliberately modest, to match what an empirical study can defend:

- **A formal, decision-relative sufficiency definition** (as in §6.1), presented as a specialization of Value of Information. The contribution is the operationalization for autonomous preprocessing, not the underlying decision theory.
- **A characterization of the prior–evidence boundary** expressed as testable predictors: a statement of which dataset/decision properties move an instance from prior-decidable to data-contingent. If H2 holds, this characterization is the bridge from empirical result to a transferable principle.

⚠️ The specification does **not** claim an information-theoretic framework, a new bound, or a formal proof. Any such claim would constitute overclaiming for an empirical paper and is explicitly excluded.

---

## 10. Empirical Contribution

The empirical core is the evidence for the discovery statement: *a measurable, model-transferable subset of autonomous preprocessing decisions cannot be made correctly without dataset-specific evidence; this subset is predictable in advance; and current agents fail on it confidently.*

Concretely, the empirical artifacts are: the instance-level benchmark with independent regime labels and a known agree/conflict ratio; the sufficiency curves and evidence-requiring fraction per decision type; the regime predictor and its cross-model transfer measurement; and the calibration/abstention analysis relating confidence to sufficiency. All effects are to be reported with effect sizes and significance, not point means alone. (Experimental procedures, datasets, and metrics are specified in a later document.)

---

## 11. Unit of Analysis (Decision Instance)

The unit of analysis is the **preprocessing decision instance**: a single decision (e.g., "how to impute column C in dataset D") on a specific *(decision type, column/feature, dataset)* tuple, evaluated for a specified agent and information representation.

Rationale (locked): the prior-decidable / data-contingent property is **not** a property of a decision *type* in the abstract — the same decision type can be prior-decidable on one dataset and data-contingent on another. Treating the property as instance-level (and graded/probabilistic across instances) is what makes the taxonomy defensible and what allows §5 H2 to be framed as prediction over instances rather than classification of types. This choice determines corpus construction, labeling, and the statistical model, and is **fixed for the remainder of the project**; revisiting it would invalidate downstream work.

Aggregation to the decision-*type* level (e.g., "X% of imputation instances are data-contingent") is permitted only as a *summary* of instance-level results, never as the unit of measurement.

---

## 12. Variables

Specified at the conceptual level (operational definitions are deferred to the methodology document; see §17).

**Independent / manipulated.**
- Information representation provided to the agent — an ordered (though not strictly nested; see §13 A3) ablation ladder, conceptually from richest to sparsest: raw rows → row sample → empirical distribution / summary statistics → schema + column semantics → type-only signature.
- Model family / scale (for the cross-model transfer test).
- Decision type (the preprocessing decision categories in scope — to be enumerated in §17 Q4).

**Dependent / measured.**
- Decision correctness against an *independent* ground truth, within tolerance τ.
- Agent stated confidence and/or abstention behavior.
- Run-to-run decision consistency (under fixed inputs, varied seed).

**Constructed / derived.**
- Regime label (prior-decidable / data-contingent) — assigned independently of the ablation measurement.
- Sufficiency curve and evidence-requiring fraction (per decision type).
- Prior-over-reliance rate on conflict instances.
- Calibration error and selective-prediction metrics relating confidence to sufficiency.
- Predictor transfer score across model families.

**Controlled / held constant.**
- Downstream objective and oracle model family (for the correctness oracle).
- Prompt template; tolerance τ; dataset-domain stratification.

**Confounds requiring explicit control.**
- ⚠️ Parametric priors of the agent (addressed via cross-model replication and the conflict design).
- ⚠️ Pretraining memorization of public benchmark datasets (a model may have seen the dataset; this contaminates "decision from priors"). Must be controlled (e.g., curated/synthetic or held-out data) — **unresolved**, see §16.
- Prompt sensitivity / formatting effects.

---

## 13. Assumptions

| # | Assumption | Support | Note |
|---|---|---|---|
| A1 | A "correct" preprocessing decision can be defined for the instances we study | Partially supported | Defensible only for prior–data conflict cases and via a controlled downstream oracle; **not** assumed universally. Correctness is task-relative. |
| A2 | An LLM agent is a valid *instrument* for studying information sufficiency | Partially supported | Its priors are uncontrolled information; mitigated by making priors an object of study (H3) and by cross-model replication. ⚠️ Validity is itself part of what the study tests. |
| A3 | The information ladder is a meaningful ordering | Partially supported | ⚠️ Representations are **not strictly nested** (aggregate statistics can reveal what samples hide). Ladder is an ordering of *richness for a decision*, not set inclusion; must be justified per decision type. |
| A4 | Decisions can be analyzed as instances with their own information need | Partially supported | ⚠️ Decisions interact (imputation depends on encoding). Instance-level analysis must account for interaction or scope to decisions treatable as separable. |
| A5 | The prior-decidable / data-contingent distinction is graded and predictable | Unsupported ⚠️ | This is H1–H2; assumed only as a hypothesis to test, not as a premise. |
| A6 | Findings generalize across data domains and model generations | Unsupported ⚠️ | Addressed by domain stratification and cross-model replication; external validity is bounded and must be scoped honestly. |
| A7 | A balanced (agree + conflict) corpus can be constructed with a known base rate | Partially supported | Construction feasibility unverified; if conflict cases cannot be generated cleanly, H3 weakens. |
| A8 | Confidence/abstention can be elicited meaningfully from agents | Partially supported | Confidence elicitation from LLMs is known to be fragile; H4 depends on a defensible elicitation protocol (deferred to methodology). |

---

## 14. Threats to Validity

**Construct validity.**
- "Correct preprocessing decision" may be ill-defined or conflated with downstream performance. *Mitigation:* pin correctness to prior–data conflict instances with planted ground truth, corroborated by a confound-controlled downstream oracle; report agreement between the two as a validity check.
- The regime label may be circular if derived from the same ablation it is meant to explain. *Mitigation:* assign regime labels independently of the ablation measurement.

**Internal validity.**
- Prior confound: agents may decide correctly from priors, so a sufficiency result reflects the (model, task) pair, not the task. *Mitigation:* cross-model replication; treat priors as object of study.
- Memorization confound: public datasets may be in pretraining. *Mitigation:* curated/synthetic or held-out data. ⚠️ Unresolved at v1.

**External validity.**
- Domain narrowness (e.g., only Kaggle-style data) and model-generation shelf-life. *Mitigation:* multiple domains; cross-model transfer as the durable claim; explicit scoping of the conclusion.

**Statistical conclusion validity.**
- Multiple comparisons across decision types and models; risk of false positives. *Mitigation:* pre-registered hypotheses, effect-size reporting, correction for multiplicity.

**Selection validity.**
- Selecting on the dependent variable (conflict-only corpus) would manufacture the over-reliance result. *Mitigation:* balanced corpus with reported base rate (§13 A7).

---

## 15. Success Criteria

The project is scientifically successful if it produces a defensible answer to RQ, **whether or not the hypotheses confirm**. Per-hypothesis criteria:

- **H1 success:** evidence-requiring fraction significantly > 0 with a non-trivial effect size on a balanced corpus.
- **H2 success (primary bar):** a feature-based regime predictor beats an informative baseline *and* transfers across ≥ two model families above chance. **This is the threshold for a strong-venue empirical contribution.**
- **H3 success:** conflict-case error rate significantly exceeds the evidence-equipped baseline.
- **H4 success:** confidence fails to separate correct from incorrect on data-contingent instances (i.e., demonstrable miscalibration of information need).

**Publication-tier guidance.** H1 + H3 alone → a sound but modest empirical paper. H2 (predictability + transfer) is what elevates it to a durable, strong-venue result. H4 strengthens the practical implication.

**Refutation is still a result.** If H2 fails (boundary not predictable / not transferable), the honest finding — "agents' preprocessing decisions depend on dataset-specific evidence in ways that are *not* predictable in advance" — is publishable as a cautionary result, at a lower tier.

**Kill criterion.** If H1 itself fails (no measurable evidence-requiring fraction on a clean corpus), the central premise is false and the program must be reformulated rather than continued.

---

## 16. Open Research Risks

- ⚠️ **Novelty risk (highest):** a recent (2024–2026) paper may already have run a metadata-vs-raw ablation for LLM preprocessing/cleaning and characterized this boundary. If so, the contribution narrows to the predictability/transfer and miscalibration results. Must be checked before commitment (§17 Q2).
- ⚠️ **H2 non-transfer:** the regime predictor may fit one model family and fail to transfer, collapsing the durable claim. Probability non-trivial; the project must be prepared to report this as the (weaker) finding.
- ⚠️ **Ground-truth fragility:** there may be no clean, non-circular way to label "correct" decisions outside the planted-conflict subset; this would shrink the studyable population.
- ⚠️ **Memorization contamination:** if public datasets are in pretraining, "decision from priors" is contaminated; curated/synthetic data may reduce realism in exchange for control — a tension with no free resolution.
- ⚠️ **Confidence elicitation validity:** if agent confidence cannot be elicited reliably, H4 is untestable as stated.
- **Cost / feasibility:** cross-model replication and a balanced curated corpus are resource-intensive; under-resourcing drops the paper a tier (see §15).

---

## 17. Questions That Must Still Be Answered Before Implementation

These are research-definition questions, not engineering questions. Each must be closed before the methodology document is written.

- **Q1 — Unit of analysis.** Confirmed: the decision *instance* (§11). No further action; recorded here for traceability.
- **Q2 — Targeted novelty search.** Run a focused 2025–2026 search for "metadata vs raw data ablation for LLM data preprocessing / cleaning" and for any existing prior-decidable/data-contingent characterization. Outcome determines the final novelty statement (§7). **Blocking.**
- **Q3 — Operational definition of "correct."** Fix the tolerance τ and the downstream objective; decide the relative weight of (a) planted-conflict ground truth vs (b) the downstream oracle.
- **Q4 — Decision taxonomy and scope.** Enumerate which preprocessing decision types are in scope, and which (interacting) decisions are excluded under §13 A4.
- **Q5 — Information ladder.** Define the exact rungs of the ablation ladder and justify the ordering per decision type given §13 A3 (non-nesting).
- **Q6 — Regime-labeling protocol.** Define how regime labels are assigned *independently* of the ablation, to avoid circularity (§14).
- **Q7 — Corpus composition.** Decide the agree/conflict base rate and how conflict instances are generated (curated, synthetic, or sourced) while controlling memorization (§16).
- **Q8 — Model set.** Specify which model families/scales constitute the cross-model transfer test (minimum two distinct families per §15 H2).
- **Q9 — Confidence/abstention elicitation.** Decide how confidence and abstention are elicited and validated (precondition for H4).
- **Q10 — Statistical plan.** Pre-register hypotheses, effect-size measures, and multiplicity correction (§14).
- **Q11 — External-validity scope.** Decide the domain set and the honest boundary of the generalization claim (§14).

---

*End of Research Specification v1. This document is frozen as the source of truth for the research problem. Changes are versioned (v1.1, v2, …) with a dated changelog. The next document is the Methodology Specification, to be drafted only after Q2–Q11 are resolved.*

---

## Amendments

> **Amendment (2026-06-27, OD-1):** The downstream family set and oracle correctness policy are governed by Research Decision OD-1 (`docs/decisions/OD-1.md`). Annotation re: the H3 scope statement — H3's conflict regime may be **model-class-dependent** (it can be inconsequential under tree models and surface under linear models); the information-sufficiency thesis is unchanged. Cross-reference only; the frozen body above is unchanged.
