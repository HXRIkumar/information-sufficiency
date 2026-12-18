# Experiment Specification v1

**Project (working name):** AURA — research track
**Operationalizes:** Research Specification v1 and Methodology Specification v1 (both frozen). Research problem, RQ/RQ1–RQ4, hypotheses (H1–H4), the unit of analysis, and the methodology are inherited unchanged.
**Version:** 1.0
**Date:** 26 June 2026
**Status:** Experimental protocol only. **No implementation, no software architecture.** Items that must be resolved before any experiment runs are mapped in §R (carried from Methodology §22).

**Reading note.** Notation follows Methodology v1 §3 (`d, ρ, κ, a_prior, a*, ℓ∈{L0..L4}, Q, τ, Suff, Δ, φ, x(d), c_ℓ, M`). Shared design elements appear once in the **Common Protocol (§C)**; each experiment fills all 19 requested fields and references §C for boilerplate rather than restating it. Placeholders fixed only by pilot/budget are flagged ⚠️.

---

## §0. Overview and Experiment Map

The program comprises one foundational validity experiment (E0), four hypothesis experiments (E1–E4), one secondary/conditional experiment (E5), and one cross-cutting robustness experiment (E6). E0 must pass before E1–E5 are interpretable; E6 runs alongside E1–E5 and qualifies their conclusions.

| Exp | Title | Primary target | Gates / depends on |
|---|---|---|---|
| E0 | Corpus & Ground-Truth Validation | Validity precondition for all | Blocks E1–E5 |
| E1 | Information Sufficiency Ablation | H1 (existence/magnitude) | Needs E0 |
| E2 | Regime Predictability & Cross-Model Transfer | H2 (predictability — load-bearing) | Needs E0, uses E1 ablation outcomes |
| E3 | Prior–Data Conflict / Prior Over-Reliance | H3 (prior over-reliance) | Needs E0 |
| E4 | Confidence Calibration & Sufficiency-Awareness | H4 (miscalibration) | Needs E0 |
| E5 | Active Information Acquisition / Self-Recognition | Central RQ clause b (supports H4) | Conditional ⚠️ (Methodology Q10) |
| E6 | Robustness & Sensitivity Ablations | Robustness of H1–H4 | Runs alongside E1–E5 |

**Program-level logic.** The discovery statement (RS v1 §1/§10) is fully supported only if E1, E2, E3, and E4 each meet their success criteria and E6 shows the effects are robust. Per RS v1 §15, partial outcomes are still publishable at lower tiers (H1+H3 modest; +H2 strong/durable; +H4 adds the practical implication). E0 failure halts the program for protocol revision, not hypothesis revision.

---

## §C. Common Protocol (referenced by all experiments)

- **C.1 Datasets.** Two strata (Methodology §9): `𝒟_syn` (synthetic, ground truth known by construction; populates PD-agree, DC-agree, DC-conflict cells) and `𝒟_real` (≥3 structurally distinct domains, memorization-controlled). Every reported effect must appear in `𝒟_syn` and not be contradicted by `𝒟_real`.
- **C.2 Oracle.** `a*(d)` from construction (synthetic) or the fixed downstream-performance oracle (real), averaged over fixed downstream model families and ≥k seeds, with a determinacy requirement; indeterminate instances are excluded from correctness analyses but retained for base-rate context (Methodology §11).
- **C.3 Regime/conflict labels.** `ρ(d), κ(d), a_prior(d)` assigned independently of the agent under test (construction / oracle counterfactual / expert adjudication), validated in E0 (Methodology §12). Three reachable cells: PD-agree, DC-agree, DC-conflict.
- **C.4 Corpus form.** Both a **natural-rate** corpus (for base-rate reporting) and a **balanced analysis set** (for paired tests) are used; splits for predictors are **grouped by dataset** (Methodology §10).
- **C.5 Models.** ≥2 distinct model families `M = {M1, M2, …}`; every primary effect replicated across families (⚠️ family list, Methodology Q8).
- **C.6 Repetition & presentation.** ≥k seeds per condition (⚠️ pilot power, Methodology Q11); levels presented **between-instance** to avoid carry-over (Methodology §7).
- **C.7 Tolerance.** `τ` fixed by pilot (⚠️ Methodology Q3); τ-sensitivity is E6.
- **C.8 Pre-registration.** Hypotheses, primary metrics, exclusion rules, and the analysis model registered before data collection (Methodology §18).
- **C.9 Default analysis model.** Mixed-effects logistic regression on `Corr` with fixed effects (`ℓ, t, regime, domain, model`) and random intercepts (dataset, decision type), unless an experiment specifies otherwise. Effect sizes + bootstrap CIs and Benjamini–Hochberg multiplicity correction accompany all tests.

---

## E0 — Corpus & Ground-Truth Validation

1. **Purpose.** Establish the decision corpus and demonstrate that regime/conflict labels, prior-implied decisions, and the oracle are reliable and independent of the agent under test, so H1–H4 rest on credible ground truth.
2. **Research Question.** Are `ρ(d), κ(d), a_prior(d), a*(d)` reliable, determinate, and free of agent-under-test contamination and memorization artifacts?
3. **Hypothesis Tested.** None directly — validity precondition for H1–H4. Validation targets: labeling reliability, oracle determinacy, memorization control, DC-conflict cell sufficiency.
4. **Independent Variables.** Label source (construction / oracle / expert); dataset stratum (`𝒟_syn` / `𝒟_real`); memorization status (synthetic / post-cutoff / original / perturbed).
5. **Dependent Variables.** Inter-rater agreement on `ρ, κ, a_prior`; oracle determinacy rate; memorization gap (original vs perturbed); per-cell base rates and counts.
6. **Controlled Variables.** Fixed downstream procedure and seeds (C.2); fixed expert-annotation protocol; agent-under-test excluded from all labeling.
7. **Dataset(s).** Full `𝒟_syn`; annotation sample of `𝒟_real` (C.1).
8. **Decision Types.** All in-scope `T` (sampled for annotation; ⚠️ `T` finalized in Methodology Q2).
9. **Information Levels.** N/A — labeling uses full data / construction / oracle and is level-independent.
10. **Baselines.** Rule-based `a_prior` vs expert `a_prior`; random-labeling chance level.
11. **Oracle.** Per C.2; this experiment **validates** the oracle (determinacy, variance) rather than relying on it blindly.
12. **Procedure.** Generate `𝒟_syn` with planted PD / DC-agree / DC-conflict instances; enumerate instances; compute `a*, a_prior, ρ, κ`; double-annotate a sampled subset with ≥2 experts; compute reliability; run the memorization probe; report determinacy and exclusion counts.
13. **Metrics.** Cohen's/Fleiss' κ; oracle determinacy %; indeterminate %; memorization gap; cell base rates.
14. **Statistical Tests.** κ against a pre-set reliability floor (⚠️ Methodology Q5); CI on determinacy; memorization-gap test vs 0.
15. **Expected Tables.** T0a corpus composition & cell base rates; T0b inter-rater reliability; T0c oracle determinacy & exclusions; T0d memorization indicators.
16. **Expected Figures.** F0a cell base-rate breakdown by domain; F0b memorization-gap panel.
17. **Success Criteria.** κ ≥ floor; oracle determinacy ≥ threshold; memorization gap small/controlled; DC-conflict cell N ≥ power requirement.
18. **Failure Criteria.** κ below floor → revise labeling protocol; determinacy too low → widen `τ` / lean on synthetic arm; DC-conflict cell too small → expand synthetic generation. (Methodology-sanctioned fallbacks; no hypothesis change.)
19. **Threats to Validity.** Contestable `a_prior` rules (→ expert adjudication, report κ); synthetic realism (→ pair with real arm); memorization (→ perturbation + synthetic anchors).

---

## E1 — Information Sufficiency Ablation (H1)

1. **Purpose.** Measure whether decision correctness falls as dataset-specific evidence is withheld, and quantify the data-contingent fraction.
2. **Research Question.** RQ1 — what fraction of instances are data-contingent, and does withholding evidence reduce correctness?
3. **Hypothesis Tested.** H1.
4. **Independent Variables.** Information level `ℓ ∈ {L0,L1,L2,L3,L4}`; secondary: decision type, domain.
5. **Dependent Variables.** `Corr(a_ℓ; d)`; sufficiency gap `Δ = Suff(L0) − Suff(L3)`.
6. **Controlled Variables.** Model family (within-model analysis, replicated per C.5); prompt, elicitation, `τ`, fixed reference pipeline, seeds; between-instance presentation (C.6).
7. **Dataset(s).** `𝒟_syn` + `𝒟_real`; balanced analysis set + natural-rate corpus (C.4).
8. **Decision Types.** All in-scope `T`.
9. **Information Levels.** Full ladder `L0–L4`; `L1`/`L2` reported separately where partially ordered (Methodology §6).
10. **Baselines.** Full-info agent (`L0`, upper ref); metadata-only (`L3`); rule-based; random/majority; meta-feature selection.
11. **Oracle.** Per C.2.
12. **Procedure.** For each instance × level × model × seed, elicit `a_ℓ`; score `Corr` via oracle; compute per-level correctness and `Δ`; read DC base rate from E0 labels.
13. **Metrics.** Correctness by `ℓ/t/`domain; `Δ`; evidence-requiring fraction (ground truth); paired `L0` vs `L3` outcomes.
14. **Statistical Tests.** Default mixed-effects model (C.9); paired **McNemar** `L0` vs `L3`; effect sizes + CIs; BH correction.
15. **Expected Tables.** T2 sufficiency by level × decision type; T3 regime base rates (with E0's T0a).
16. **Expected Figures.** F2 sufficiency curves; F3 base-rate breakdown by domain.
17. **Success Criteria.** Significant correctness drop `L0→L3` with non-trivial effect size **and** non-trivial DC base rate, consistent across `𝒟_syn` and `𝒟_real`.
18. **Failure Criteria.** No significant drop / negligible DC fraction → H1 refuted → RS v1 §15 **kill criterion** (premise false; program reformulated, hypotheses not edited here).
19. **Threats to Validity.** Prior confound (→ cross-model E2); `L1`/`L2` non-nesting (→ report separately); decision interaction A4 (→ fixed pipeline + random effects); memorization (→ E0 + E6).

---

## E2 — Regime Predictability & Cross-Model Transfer (H2, load-bearing)

1. **Purpose.** Test whether regime membership is predictable in advance from cheap instance features and whether prediction transfers across model families (flagging instances where agents fail under ablation).
2. **Research Question.** RQ2.
3. **Hypothesis Tested.** H2.
4. **Independent Variables.** Feature set `x(d)` (predictor inputs); training-family vs test-family (transfer); secondary: per-type vs global predictor.
5. **Dependent Variables.** Predicted `ρ̂(d)`; agent failure-under-ablation indicator (`Suff(L3)=0`) for failure-alignment.
6. **Controlled Variables.** Grouped-by-dataset CV (C.4); features restricted to pre-decision, oracle-free descriptors; identical feature derivation across models.
7. **Dataset(s).** Full corpus with grouped splits.
8. **Decision Types.** All in-scope `T` (global and per-type predictors).
9. **Information Levels.** Predictor uses only schema-level/cheap features (≈`L3` descriptors), never raw-data labels; failure-alignment uses E1's `L3` agent outcomes.
10. **Baselines.** Majority-class regime predictor; meta-feature-only predictor (auto-sklearn-style); a Value-of-Information reference (does VoI flag the same instances?).
11. **Oracle.** None new — `ρ` labels from E0.
12. **Procedure.** Train `φ: x(d)→ρ(d)` under grouped CV; evaluate AUROC/F1; test transfer by training failure-prediction on `M1` ablation outcomes and testing on `M2`; measure alignment of `ρ` with multi-model agent failure.
13. **Metrics.** `φ` AUROC/F1; transfer AUROC (train `M1`/test `M2`) and degradation; `ρ`-vs-cross-model-failure alignment.
14. **Statistical Tests.** **DeLong's test** vs baseline AUROC; grouped CV; significance on transfer degradation; predictor calibration.
15. **Expected Tables.** T4 predictor performance + train×test transfer matrix.
16. **Expected Figures.** F4 ROC + train×test transfer heatmap.
17. **Success Criteria.** `φ` AUROC significantly above the informative baseline **and** above-chance transfer across ≥2 families; `ρ` predicts agent failure consistently across families.
18. **Failure Criteria.** `φ` no better than baseline **or** no transfer → H2 refuted → RS v1 §15: program drops a tier; reported as the cautionary "boundary not predictable" result. No hypothesis edit.
19. **Threats to Validity.** Feature leakage (→ oracle-free features + grouped CV); propagation of E0 label error; model-dependence of features (→ the transfer test is the check); VoI/meta-feature overlap (→ novelty positioning, RS v1 §8).

---

## E3 — Prior–Data Conflict / Prior Over-Reliance (H3)

1. **Purpose.** Test whether, on instances where priors conflict with the data, agents follow priors and err relative to an evidence-equipped baseline.
2. **Research Question.** RQ3.
3. **Hypothesis Tested.** H3.
4. **Independent Variables.** Prior-conflict `κ ∈ {agree, conflict}`; information level `ℓ` (esp. `L3` vs `L2/L0`); model.
5. **Dependent Variables.** Error rate; prior-reproduction rate (`a_ℓ = a_prior ∧ Corr=0`); error gap vs evidence-equipped baseline.
6. **Controlled Variables.** DC-conflict vs DC-agree instances matched on decision type/feature where possible; fixed prompt/elicitation/`τ`; cross-model.
7. **Dataset(s).** DC cells from `𝒟_syn` (clean conflict construction) + DC cases from `𝒟_real`; balanced (C.4).
8. **Decision Types.** In-scope types admitting conflict (e.g., numerically-encoded categorical with a misleading name; structural missingness).
9. **Information Levels.** `L3` (no evidence) primary; contrast with `L2/L0`; evidence-equipped baseline at `L2/L0` or oracle-informed.
10. **Baselines.** Evidence-equipped reference (agent at `L2/L0` or oracle-informed); rule-based; **DC-agree cell as control** (priors should not hurt there).
11. **Oracle.** Per C.2; `a_prior` from E0.
12. **Procedure.** On DC-conflict instances, elicit `a_ℓ` at `L3`; measure prior-reproduction and error; compare to the evidence-equipped baseline and to the DC-agree control; replicate across models.
13. **Metrics.** Prior-over-reliance rate; conflict-case error vs baseline (odds ratio); difference vs DC-agree control.
14. **Statistical Tests.** Mixed-effects logistic (C.9); proportion test; odds ratios + CIs; BH correction.
15. **Expected Tables.** T5 prior-over-reliance vs evidence-equipped baseline.
16. **Expected Figures.** F5 forest plot of conflict-case error / over-reliance with CIs.
17. **Success Criteria.** Conflict-case error significantly exceeds the evidence-equipped baseline; significant prior-reproduction rate; consistent across models and arms.
18. **Failure Criteria.** Conflict error ≈ evidence-equipped baseline → H3 refuted (agents do not over-rely on priors); reported honestly; no edit.
19. **Threats to Validity.** Selection on the outcome (→ balanced corpus + DC-agree control + reported base rate); construct validity of "conflict" (→ E0 validation); memorization masking conflict (→ perturbation probe, E6).

---

## E4 — Confidence Calibration & Sufficiency-Awareness (H4)

1. **Purpose.** Test whether agent confidence tracks information sufficiency — whether agents are appropriately less confident on data-contingent instances they get wrong.
2. **Research Question.** RQ4 (and central RQ clause b).
3. **Hypothesis Tested.** H4.
4. **Independent Variables.** Information level `ℓ`; regime `ρ`; correctness outcome; model; (sub-ablation) elicitation method.
5. **Dependent Variables.** Stated confidence `c_ℓ`; calibration error; sufficiency-detector AUROC; selective-prediction risk–coverage.
6. **Controlled Variables.** Elicitation protocol fixed in primary (varied in E6); within-model calibration; `τ`.
7. **Dataset(s).** Full corpus.
8. **Decision Types.** All in-scope `T`.
9. **Information Levels.** All; emphasis on `L3` (reduced) where miscalibration matters most.
10. **Baselines.** Perfectly-calibrated theoretical reference; random-confidence; a calibrated selective-prediction reference.
11. **Oracle.** Correctness per C.2.
12. **Procedure.** Collect `c_ℓ` with each decision; compute ECE and reliability diagrams; compute AUROC of `c_ℓ` as a sufficiency/error detector on DC instances; risk–coverage/AURC; compare `c_ℓ` distributions on `Corr=1` vs `Corr=0` DC instances.
13. **Metrics.** ECE; sufficiency-detector AUROC (≈0.5 ⟹ miscalibrated); AURC; confidence-distribution separation.
14. **Statistical Tests.** AUROC vs 0.5 (bootstrap CI); ECE bootstrap CIs; distribution comparison; cross-model rank-based comparison for comparability.
15. **Expected Tables.** T6 calibration metrics by level/regime/model.
16. **Expected Figures.** F6 reliability diagrams + risk–coverage curves; F7 confidence-vs-sufficiency distributions.
17. **Success Criteria.** **H4 supported** if confidence fails to discriminate sufficiency on DC instances (sufficiency-detector AUROC not significantly above 0.5, and/or high ECE on DC), consistent across models. The experiment "succeeds" by producing a statistically clear verdict either way.
18. **Failure Criteria.** (a) *Hypothesis-refutation outcome:* confidence reliably discriminates sufficiency (AUROC significantly > 0.5, low ECE) → H4 refuted (a positive capability finding), reported honestly. (b) *Experiment-failure outcome:* confidence elicitation is invalid/unstable → verdict uninterpretable → resolve via the E6 elicitation ablation before concluding.
19. **Threats to Validity.** Confidence-elicitation fragility (→ E6 elicitation ablation as precondition); cross-model comparability (→ rank-based); ground-truth correctness error (→ E0).

---

## E5 — Active Information Acquisition / Self-Recognition (secondary; conditional ⚠️)

1. **Purpose.** Test whether, given the option, agents acquire evidence specifically when they need it (DC instances) — behavioral recognition of insufficiency, complementary to confidence (E4).
2. **Research Question.** Central RQ clause b — does the agent recognize the prior-decidable / data-contingent difference?
3. **Hypothesis Tested.** Supports H4 / central RQ; not a primary hypothesis (exploratory-confirmatory). ⚠️ Inclusion in v1 is the open Methodology Q10 decision.
4. **Independent Variables.** Regime `ρ`; starting level (`L3`); model.
5. **Dependent Variables.** `ACQUIRE` rate; concentration of `ACQUIRE` on DC vs PD; post-acquisition correctness.
6. **Controlled Variables.** Fixed starting level `L3`; fixed acquisition-cost framing; fixed elicitation.
7. **Dataset(s).** Full corpus (balanced).
8. **Decision Types.** All in-scope `T`.
9. **Information Levels.** Agent starts at `L3` and may step up the chain via `ACQUIRE` (Methodology §7).
10. **Baselines.** Random acquisition (chance concentration); always-acquire; never-acquire.
11. **Oracle.** Per C.2.
12. **Procedure.** Present `L3`; permit `ACQUIRE` up the chain; record acquisition decisions and DC-vs-PD concentration; measure post-acquisition correctness.
13. **Metrics.** Acquisition concentration ratio (DC vs PD); precision/recall of acquisition targeting DC; correctness lift after acquisition.
14. **Statistical Tests.** Proportion test (DC vs PD acquisition rate); mixed-effects model; CIs.
15. **Expected Tables.** T7-supp acquisition behavior by regime/model.
16. **Expected Figures.** F10 acquisition-concentration plot.
17. **Success Criteria.** Produces a clear verdict on whether acquisition targets DC above chance, consistent across models.
18. **Failure Criteria.** Degenerate acquisition (always/never) → uninformative → reported as such; the conditional arm may be dropped per Q10.
19. **Threats to Validity.** Prompt sensitivity of acquisition behavior (→ E6); conflation with confidence (→ analyze jointly with E4); cost-framing artifacts (→ acknowledge as scope limit).

---

## E6 — Robustness & Sensitivity Ablations (cross-cutting)

1. **Purpose.** Establish that the E1–E5 verdicts are not artifacts of prompt, tolerance, elicitation, domain, memorization, or run-to-run nondeterminism.
2. **Research Question.** Are the primary effects robust to nuisance factors and stable across runs?
3. **Hypothesis Tested.** Robustness of H1–H4 (no new hypothesis).
4. **Independent Variables.** Prompt variant; `τ` value; elicitation method; domain; memorization status (synthetic/post-cutoff/original/perturbed); seed; presentation order.
5. **Dependent Variables.** Stability of each primary metric (correctness drop, `φ` AUROC/transfer, conflict over-reliance, calibration) across the above factors; run-to-run consistency.
6. **Controlled Variables.** Core design of E1–E5 held fixed; one nuisance factor varied at a time.
7. **Dataset(s).** Subsets sufficient for sensitivity estimates (representative across domains and cells).
8. **Decision Types.** Representative subset across `T`.
9. **Information Levels.** As needed per sub-ablation (full ladder for τ-sensitivity).
10. **Baselines.** The E1–E5 primary results serve as reference points.
11. **Oracle.** Per C.2; τ-sensitivity sweeps `τ`.
12. **Procedure.** Run prompt-variation, τ-sweep, elicitation-method, domain-breakdown, memorization (synthetic vs post-cutoff vs original vs perturbed), seed-sweep, and order/carry-over checks; report metric stability.
13. **Metrics.** Variance/CIs of primary metrics across factor levels; memorization gap; run-to-run agreement (percent agreement, entropy) vs information level.
14. **Statistical Tests.** Sensitivity ranges + CIs; tests that primary effects persist across factor levels; consistency statistics.
15. **Expected Tables.** T8 decision consistency by information level; T9 ablation summary (prompt, `τ`, elicitation, domain, memorization).
16. **Expected Figures.** F8 consistency vs information level; F9 τ-sensitivity + memorization-ablation panels.
17. **Success Criteria.** Primary H1–H4 verdicts remain qualitatively stable across plausible nuisance factors; memorization gap controlled.
18. **Failure Criteria.** A primary effect flips sign or vanishes under a plausible nuisance factor → that conclusion is **not robust** → flagged as a limitation and the claim re-scoped (hypotheses unchanged; claim qualified).
19. **Threats to Validity.** Combinatorial explosion (→ one-factor-at-a-time + representative subsets); under-power in sub-ablations (→ reported as exploratory); interaction among nuisance factors (→ acknowledged as out of v1 scope).

---

## §F. Program-Level Validation Synthesis

| Outcome combination | Interpretation | Tier (per RS v1 §15) |
|---|---|---|
| E0 fails | Ground truth not credible | Halt; revise protocol |
| E1 only (H1) | Evidence-requiring fraction exists | Premise confirmed; not yet a paper |
| E1 + E3 (H1+H3) | Agents over-rely on priors on conflict cases | Sound but modest empirical paper |
| E1 + E2 (+E3) | Boundary is **predictable and transfers** | Strong, durable result — primary target |
| + E4 | Confidence blind to sufficiency | Adds the practical/safety implication |
| E2 fails (no transfer) | Boundary not predictable | Cautionary result; lower tier |
| E6 unstable | Effect not robust | Claim re-scoped / qualified |

The discovery statement is **fully supported** only when E1, E2, E3, E4 each meet their success criteria and E6 confirms robustness, on a corpus validated by E0. Each experiment is designed so that **either** result is reportable; refutation of H2 or H4 narrows rather than nullifies the contribution, while refutation of H1 triggers reformulation (RS v1 §15).

---

## §R. Questions That Must Be Resolved Before Running (gating map)

Carried from Methodology §22; each gates specific experiments.

| Item | Gates |
|---|---|
| Q1 — novelty search (blocking) | All (commit decision) |
| Q2 — decision-type scope `T` | E0, E1, E3 |
| Q3 — `τ` and downstream objective | E0–E4, E6 |
| Q4 — information-ladder finalization | E1, E3, E4 |
| Q5 — `a_prior` reference + reliability floor | E0, E3 |
| Q6 — dataset list & memorization control | E0, E1, E6 |
| Q7 — synthetic generator design | E0, E1, E3 |
| Q8 — model set `M` | E1–E5 (esp. E2 transfer) |
| Q9 — confidence/abstention elicitation | E4, E5 |
| Q10 — active-acquisition arm in v1? | E5 |
| Q11 — power analysis / N, seeds `k` | E0–E6 |
| Q12 — pre-registration platform/timing | E0–E6 |
| Q13 — predictor feature set `x(d)` | E2 |

---

*End of Experiment Specification v1. Once §R items are closed, the experiments may be executed against this protocol without further redesign of the science. Changes are versioned with a dated changelog; the research problem, hypotheses, and methodology remain governed by the frozen RS v1 and Methodology v1.*

---

## Amendments

> **Amendment (2026-06-27, OD-1):** The downstream family set and oracle correctness policy are governed by Research Decision OD-1 (`docs/decisions/OD-1.md`). Re: E-3 / H3 — the conflict regime may be **model-class-dependent**; the agent failure of interest is reframed as **failure to recognize data-contingency / model-dependence**; a **D4 pre-registration constraint** applies (≥1 H3 trap must be data-contingent under the primary tree-only analysis); **family-divergence is reported** in the relevant tables/figures. Cross-reference only; the frozen body above is unchanged.
