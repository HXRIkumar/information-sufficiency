# Oracle Design Specification v1

**Project (working name):** AURA — research track
**Component:** M-ORACLE (Prototype Design v1 §5). The oracle defines **correctness** for the entire program; every hypothesis verdict depends on it.
**Governed by (frozen):** Methodology Spec v1 §11, Research Decisions v1 Q3 (τ as a noise-relative statistical-indifference band), Prototype Design v1. This document designs the oracle only; other modules appear only at the interface boundary.
**Version:** 1.0 · **Date:** 26 June 2026

**Design stance.** The oracle is a measurement instrument for *decision correctness*, not a preprocessing optimizer. Two non-negotiables: (a) it is **agent-independent and information-level-independent** — its output for an instance is identical regardless of which model or representation level the agent saw, so it is computed once per instance and reused; (b) it is **leakage-free internally** — the oracle's own downstream evaluation must fit all data-dependent steps on training folds only, or it would contaminate the very quantity it defines.

---

## 1. Formal Definition of the Oracle

Fix a **reference pipeline** `P_ref` that holds every preprocessing step constant except the studied decision (Methodology §5). Fix a **downstream procedure** `𝔇` (a model family + training/eval protocol + metric). For a decision instance `d = (t, f, D)` and a candidate decision `a ∈ A_t`:

- **Quality functional.** `Q(a; d)` = expected held-out downstream performance under `𝔇` when `a` is applied to feature `f` of `D` within `P_ref`. Estimated as `Q̂(a; d)` = mean over `S` evaluation seeds (and over downstream families when more than one is used).
- **Oracle-optimal decision.** `a*(d) = argmax_{a ∈ A_t} Q̂(a; d)`.
- **Acceptable set.** `𝒜*(d) = { a ∈ A_t : a is not statistically significantly worse than a*(d) by at least δ }` (the τ band, §7).
- **Correctness.** `Corr(a; d) = 1` iff `a ∈ 𝒜*(d)`, else `0`. This is the correctness signal consumed by every experiment.
- **Determinacy.** `d` is **determinate** iff `𝒜*(d) ⊊ A_t` (at least one admissible decision is significantly worse) — i.e., the instance can discriminate good from bad decisions. Otherwise it is **indeterminate** (no discrimination) and excluded from correctness analysis but retained for base-rate reporting.
- **Regime sensitivity (oracle product, label assigned elsewhere).** For an admissible counterfactual perturbation `π` of the dataset-specific evidence `E(d)` (schema/semantics held fixed), recompute `a*_π(d)`. The oracle reports whether `a*` (or `𝒜*`) changes across a perturbation family; M-LABEL turns this into `ρ(d) ∈ {PD, DC}`. The oracle never assigns the label, preserving the truth/label separation.

The oracle thus emits, per instance, the tuple `(Q̂ over A_t, a*, 𝒜*, Corr(·), determinacy, regime-sensitivity)`.

---

## 2. Inputs and Outputs

**Inputs.**

| Input | Source | Notes |
|---|---|---|
| `d = (t, f, D)` | Instance generator (boundary) | stable instance id, dataset reference, provenance (synthetic/real, perturbation status) |
| `A_t` | Decision-type registry (§4) | finite, canonical, parameter-frozen |
| `D` (+ access to `E(d)`) | Dataset manager (boundary) | content-hashed |
| Oracle config | `config/oracle.yaml` | `𝔇` spec, metric per task, `P_ref` spec, seeds `S`, downstream families, τ params `(α, δ)`, perturbation family for DC |
| Planted-truth manifest | Synthetic generator (boundary) | synthetic arm only; supplies known `a*, ρ, κ` |

**Outputs (one immutable oracle record per instance).**

```
oracle_record:
  instance_id, dataset_hash, decision_type t, feature f, arm: {synthetic|real}
  per_candidate: { a: { Q_hat, Q_var, per_seed_scores[], per_family_scores{} } }
  a_star
  acceptable_set 𝒜*            # the correctness ground truth
  correctness: { a -> 0/1 }
  determinate: bool
  indeterminacy_reason: {none|all_acceptable|insufficient_A_t|high_variance|oracle_failure}
  regime_sensitivity: { perturbation_id -> a_star_pi ; changed: bool }
  provenance: { oracle_config_hash, downstream_model_versions, seeds, code_version }
```

Outputs are written to the record store (M-LOG); M-EVAL and M-LABEL join on `instance_id`. The agent never reads this record.

---

## 3. Oracle Workflow

```mermaid
flowchart TD
    classDef step fill:#6C3483,stroke:#4A235A,color:#FFFFFF;
    classDef gate fill:#E67E22,stroke:#B9651A,color:#FFFFFF;
    classDef out fill:#2C3E50,stroke:#1B2631,color:#FFFFFF;

    A["receive instance d; look up A_t"]:::step
    B{"arm?"}:::gate
    SY["synthetic: read planted a*, rho, kappa"]:::step
    VR["verify: run downstream on synthetic; empirical a* must match planted"]:::gate
    EN["real: filter A_t by applicability"]:::step
    SC["for each a in A_t, for each seed: apply a in P_ref (train-fold fit only); train D; eval held-out Q"]:::step
    AG["aggregate Q_hat, variance over seeds/families"]:::step
    AS["a* = argmax; compute acceptable set via tau band"]:::step
    DT{"acceptable set a proper subset?"}:::gate
    SENS["regime sensitivity: recompute a* under E(d) perturbations"]:::step
    REC["emit oracle record"]:::out

    A --> B
    B -->|synthetic| SY --> VR --> REC
    B -->|real| EN --> SC --> AG --> AS --> DT
    DT -->|yes: determinate| SENS --> REC
    DT -->|no: indeterminate| REC
```

Every leaf score `(d, a, family, seed)` is cached (§8) so re-runs and downstream reuse never recompute.

---

## 4. Candidate Decision Enumeration

`A_t` is read from a **canonical registry**: per decision type, an ordered list of **fully-specified, parameter-frozen** operations. Freezing hyperparameters keeps `A_t` finite and correctness well-defined (it also introduces a bias threat, §11 T2).

| Decision type `t` | Canonical `A_t` (parameter-frozen) |
|---|---|
| Imputation | mean; median; mode; constant-sentinel; model-based (fixed k / fixed iterative spec); drop-rows; drop-column |
| Categorical encoding | one-hot; ordinal/label; target/mean (fixed smoothing); frequency; leave-as-numeric |
| Outlier handling | keep; winsorize (fixed percentiles); remove-rows (fixed rule); transform (fixed, e.g. log1p) |
| Numeric transform/scaling | none; standardize; min-max; log (shifted if needed); power (fixed family); quantile/rank |
| Type inference / treat-as | numeric; categorical; datetime; boolean; drop |

**Applicability filtering.** Only decisions valid for the instance are enumerated: target encoding requires a target; raw `log` requires positivity (else the canonical shifted variant is used or the decision excluded); ordinal encoding requires a defensible order or is excluded. If filtering leaves `|A_t| < 2`, the instance is **non-comparative** and excluded (failure F4).

---

## 5. Downstream Evaluation Protocol (`𝔇`)

The protocol that produces `Q`. Defined for rigor and leakage-safety.

- **Reference task and metric.** Each dataset has a fixed prediction target and task type recorded a priori; the metric is fixed per task (e.g., balanced accuracy or AUROC for classification; RMSE or MAE for regression). The metric is part of the oracle config and never chosen post hoc.
- **Downstream model family.** A **small, fast** primary family (e.g., gradient-boosted trees) to keep the oracle tractable (Q11; the oracle dominates compute). A **second family** (e.g., a regularized linear model) is run on a sample (and optionally in full) to test downstream-model dependence (§11 T1). Downstream hyperparameters are **fixed**, not tuned per decision (tuning would mask decision quality, §11 T2).
- **Estimation.** Repeated stratified k-fold (or repeated stratified holdout) with `S` seeds; the only thing that varies across candidates is the studied decision; everything else is `P_ref`. The same fold partitions are reused across candidates so comparisons are **paired** (critical for the τ test in §7).
- **Leakage safety (mandatory).** Any data-dependent decision (imputation statistics, encoder maps, scaler parameters, outlier thresholds) is **fit on the training fold only** and applied to the test fold. The oracle fitting all data would reward leakage and is treated as a correctness bug, guarded by a dedicated test (V2, §13).
- **Determinism.** Fold seeds, model seeds, and library versions are pinned and recorded; `Q` is reproducible.

---

## 6. Ground-Truth Construction

- **Synthetic arm.** `a*`, `ρ`, `κ` are planted by the generator; `Q` is *verified*, not discovered. The oracle runs `𝔇` on the synthetic data and checks the empirical `a*` matches the planted `a*` (V1); correctness is exact (`α` strict, `δ ≈ 0`). Synthetic is the high-internal-validity anchor and the generator self-check.
- **Real arm.** `a*` and `𝒜*` are *discovered* via §5 + the τ band (§7). `κ(d) = [a_prior(d) ≠ a*(d)]` is computed at the M-EVAL/M-LABEL join (`a_prior` from M-LABEL, `a*` from the oracle) — the oracle supplies only `a*`.
- **Regime (DC) sensitivity.** Admissible perturbations `π` of `E(d)` hold name/dtype/semantics fixed while altering distributional/relational evidence (e.g., reshape the column's distribution, alter the missingness mechanism, change the feature–target relation). `ρ`-signal = `a*` changes under some `π`. Each `π` is validity-checked so it cannot accidentally alter semantics (F9); invalid perturbations are discarded.
- **Indeterminate instances** are excluded from the correctness ground truth and retained for base-rate context (their fraction and distribution are audited, §11 T7).

---

## 7. Statistical Indifference (τ) Implementation

τ is **not a scalar** but a `(α, δ)`-parameterized, data-derived band over paired per-seed scores (Research Decision Q3). For instance `d` with paired per-seed scores `Q_{a,s}`:

1. **Identify the empirical best** `a* = argmax_a Q̂(a; d)`.
2. **Per-candidate comparison to `a*`.** For each `a ≠ a*`, form per-seed paired differences `Δ_s = Q_{a*,s} − Q_{a,s}` (same folds/seeds → paired). Test the null "a is not worse than a* by at least δ" using a one-sided paired test (paired t-test, or Wilcoxon signed-rank if normality is doubtful) at level `α`.
3. **Acceptable set.** `a ∈ 𝒜*(d)` iff we **cannot** conclude `a` is worse than `a*` by ≥ δ — i.e., the gap is statistically indistinguishable from, or smaller than, the minimum meaningful effect `δ` (an equivalence/indifference framing). `a*` is always in `𝒜*`.
4. **Within-instance multiplicity.** Because up to `|A_t| − 1` comparisons are made per instance, apply a within-instance correction (Holm) to `α` so the acceptable set is not inflated by chance.
5. **Determinacy.** `d` is determinate iff at least one `a` is significantly worse than `a*` by ≥ δ (`𝒜* ⊊ A_t`); else indeterminate (F1).
6. **Multiple downstream families.** Primary acceptability requires "not significantly worse" on the **aggregate** across families; per-family results are reported as a sensitivity check (§11 T1).
7. **Parameters.** `α` and `δ` are **postponed to the pilot** (Q3): `δ` is set to the smallest downstream-performance gap deemed practically meaningful, calibrated against the oracle's measured noise (V4); `α` is the per-comparison level pre-Holm. A **τ-sensitivity sweep** over `(α, δ)` is run in E6 to show conclusions are not artifacts of the band.
8. **Synthetic.** `δ ≈ 0`, strict `α`: correctness is exact.

This makes correctness robust to oracle noise (a decision is never marked wrong for a difference within measurement error) while remaining discriminating when a real gap exists.

---

## 8. Caching Strategy

Caching is a **feasibility requirement**, not an optimization (MR1): the oracle is the dominant compute cost and is reused across E1/E3/E4/E6.

- **Leaf cache (the expensive unit).** Key = content hash of `(dataset_hash, f, decision a, P_ref_config, downstream_family, downstream_hparams, fold_seed, code_version)`; value = scalar `Q`. Immutable; any keyed input change yields a new key (no in-place invalidation).
- **Derived caches.** `Q̂(a;d)`, `𝒜*`, `a*`, determinacy are cheap to recompute from leaves and cached for convenience only.
- **Cross-experiment reuse.** Because the oracle is agent- and level-independent, each instance's full oracle record is computed **once** and reused by every experiment that references the instance — the single largest saving.
- **Perturbation cache.** DC-sensitivity scores are cached keyed additionally by `perturbation_id`.
- **Storage.** Flat content-addressed store under `runs/.../oracle_cache/` (consistent with Prototype §11–§13); cache correctness is unit-tested (V8).

---

## 9. Failure Cases

| ID | Failure | Handling |
|---|---|---|
| F1 | Indeterminate (all decisions acceptable; no discrimination) | exclude from correctness; retain for base rates; reason = `all_acceptable` |
| F2 | Downstream training fails (degenerate column/fold) | bounded retry with new seed; if persistent, mark `oracle_failure`, exclude, log raw error |
| F3 | High oracle variance (δ band swallows all gaps) | flag `high_variance`; often becomes indeterminate; pilot must surface (V4) |
| F4 | `\|A_t\| < 2` after applicability filtering | non-comparative instance; exclude |
| F5 | Internal leakage (data-dependent step fit on full data) | **prohibited**; prevented by train-fold-only fitting; guarded by V2 — a correctness bug if it occurs |
| F6 | Synthetic verification mismatch (empirical `a*` ≠ planted) | halt instance; flag generator/oracle bug; investigate before proceeding (V1 gate) |
| F7 | Metric degeneracy (single-class fold, undefined AUROC) | fold-level guard; stratified folds; fallback metric or drop fold with logging |
| F8 | Hyperparameter-fixing bias (a decision loses only due to fixed downstream hparams) | acknowledged threat (T2); partially mitigated by second downstream family; logged |
| F9 | Invalid DC perturbation (changes semantics) | perturbation validity check; discard invalid `π` |
| F10 | Tie at top | `𝒜*` includes all statistically-tied bests; correctness well-defined |

No failure is silently dropped; each produces a logged record with a reason code so M-EVAL can account for it.

---

## 10. Computational Complexity

Let `N` = number of real instances, `ā` = mean `|A_t|`, `S` = seeds, `F` = downstream families, `k` = folds, `P` = perturbations per instance for DC.

- **Per instance (real):** `ā · S · F · k` downstream train+eval runs for correctness, plus `ā · S · F · k · P` for regime sensitivity (only on instances requiring DC determination).
- **Total real-arm oracle:** `O(N · ā · S · F · k · (1 + P))` downstream fits — this dominates total program compute (far exceeding LLM-query cost).
- **Synthetic arm:** verification only on a sample → cheap relative to real.
- **Cost levers (without biasing correctness):** small/fast downstream primary family; modest `S` balanced against τ stability (tension — too few seeds inflates variance, F3/V4); applicability filtering shrinks `ā`; **cross-experiment reuse** (compute once per instance) is the biggest amortizer; restrict full DC-sensitivity (`P`) to instances where it is needed.
- **Storage:** `O(N · ā · S · F · k)` leaf scores — small scalars, flat files.
- **No correctness-biasing shortcuts.** A cheap pre-screen to skip "obvious" instances is **not** used, because it could bias the determined population; full computation + caching is the chosen path.

---

## 11. Threats to Validity

| ID | Threat | Mitigation |
|---|---|---|
| T1 | Downstream-model dependence — `a*` is relative to `𝔇`; a different model could change it | ≥2 downstream families; report `a*` stability across families (V6); scope claims to the family |
| T2 | Hyperparameter-fixing bias — a decision loses due to fixed downstream hparams | standard defaults; second family; logged; acknowledged as a bound on the claim |
| T3 | Metric choice — `a*` depends on the chosen metric | metric fixed per dataset a priori; metric-sensitivity reported |
| T4 | Internal leakage rewards leaking decisions | train-fold-only fitting; V2 leakage probe is a hard gate |
| T5 | τ-parameter arbitrariness | pilot-grounded `δ`; τ-sensitivity sweep (E6); within-instance multiplicity correction |
| T6 | Synthetic realism — planted `a*` may not reflect real difficulty | not the oracle's to fix; two-arm corroboration at program level; oracle's V1 guards the generator |
| T7 | Indeterminacy selection bias — excluding indeterminate instances could skew the population (e.g., systematically dropping easy PD-agree cases) | report excluded fraction by cell; test whether exclusion correlates with regime; sensitivity analysis |
| T8 | Counterfactual-perturbation validity for DC | conservative perturbation family; per-`π` validity check (F9) |
| T9 | Determinacy depends on `S` and `δ` | characterize determinacy vs `S` in the pilot (V4); fix `S` accordingly |

---

## 12. Validation Strategy (validate the oracle before any experiment uses it)

The oracle is **accepted for use** only after this battery; V1–V3 and V8 are hard gates, V4–V7 must be characterized and acceptable.

- **V1 Synthetic round-trip (gate).** On synthetic fixtures with known `a*`, discovered `a*` matches planted `a*` above a pre-set agreement floor; mismatches (F6) are investigated before proceeding.
- **V2 Leakage probe (gate).** On instances with a planted leakage trap, the oracle's `Q` must *penalize* the leaking decision (i.e., train-fold fitting works). If the oracle rewards leakage, it is broken.
- **V3 Determinism (gate).** Same config + seeds → identical `Q` (within float tolerance).
- **V4 Variance characterization.** Estimate `Q` variance vs `S`; use it to set `S` and calibrate `δ` (closes part of Q3/Q11).
- **V5 Expert spot-check.** On a real-data sample, expert judgment of `a*` agrees with the oracle above chance (triangulation, not ground truth); large disagreement triggers investigation.
- **V6 Downstream-family agreement.** `a*` stability across the two downstream families on a sample; instability flags T1 severity.
- **V7 Indeterminacy audit.** Fraction and cell-distribution of indeterminate instances; check the exclusion does not bias the regime analysis (T7).
- **V8 Cache correctness (gate).** Cached value equals recomputed value; code-version change invalidates the key.

---

## 13. Unit Tests Required Before Use

Checklist; the oracle may not be used in experiments until all pass. (Tests, not implementation.)

| Test | Target | Expected | Gate |
|---|---|---|---|
| U1 enumeration | `A_t` registry | correct canonical set per type | yes |
| U2 applicability | filtering | target-encoding excluded w/o target; non-positive log handled; `\|A_t\|<2` → non-comparative | yes |
| U3 leakage guard | downstream protocol | data-dependent steps fit on train fold only; full-data fit fails the test | **yes (critical)** |
| U4 determinism | `𝔇` | identical `Q` for same seed/config | yes |
| U5 degenerate fold | `𝔇` | single-class/empty fold handled, no crash, logged | yes |
| U6 τ acceptable set | indifference test | on fixtures with known gaps, `𝒜*` matches expected; within-δ accepted, beyond-δ-and-significant rejected | **yes** |
| U7 determinacy flag | indifference test | all-acceptable → indeterminate; some-significantly-worse → determinate | yes |
| U8 within-instance multiplicity | indifference test | Holm correction applied across `\|A_t\|−1` comparisons | yes |
| U9 synthetic round-trip | ground truth | discovered `a*` == planted `a*` on fixtures | **yes** |
| U10 DC sensitivity | regime sensitivity | `a*` flips for planted-DC fixture; does **not** flip for planted-PD fixture | **yes** |
| U11 perturbation validity | regime sensitivity | semantics-altering `π` rejected | yes |
| U12 caching | cache | hit returns identical value; code-version change → new key; leaves → derived recompute | yes |
| U13 failure handling | robustness | training failure → retry then `oracle_failure`; nothing silently dropped | yes |
| U14 independence | separation invariant | no import/dependency path from agent outputs into the oracle | **yes** |
| U15 reproducibility | end-to-end | full oracle on a fixture re-derives identically | yes |

---

*End of Oracle Design Specification v1. The oracle defines correctness; until V1–V3, V8, and the U-tests pass, no experiment may consume its output. Changes are versioned with a dated changelog; correctness semantics remain governed by Methodology §11 and Research Decision Q3.*

---

## Amendments

> **Amendment (2026-06-27, OD-1):** The downstream family set and oracle correctness policy are governed by Research Decision OD-1 (`docs/decisions/OD-1.md`). Re: §5 (downstream procedure 𝔇) and §11/T1 (downstream-model dependence) — the family set is **HistGradientBoosting** (primary) + **L2-regularized Logistic Regression in a fixed, declared, out-of-scope preprocessing harness** (secondary); **RandomForest is demoted** to an optional, separately-reported robustness probe and no longer defines `a*`; correctness is **family-relative** with a three-way determinacy taxonomy (globally determinate / model-dependent / indeterminate); **family divergence is a reported outcome**. Cross-reference only; the frozen body above is unchanged.
