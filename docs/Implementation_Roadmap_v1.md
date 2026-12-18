# Implementation Roadmap v1

**Project (working name):** AURA — research track
**Builds on (frozen):** Research Spec v1, Methodology Spec v1, Experiment Spec v1, Research Decisions v1, Prototype Design v1, Oracle Design v1. This is an implementation plan only — it introduces no new science and changes no module design.
**Scope:** Decompose Prototype §14's coarse milestones into small, independently completable-and-testable units. **E5 is not built** (deferred, Research Decision Q10).
**Version:** 1.0 · **Date:** 26 June 2026

## Conventions

- **Definition of Done (per milestone):** the named artifact runs and its acceptance tests pass in CI, *independently of any later milestone*. Each milestone is a self-contained, testable increment.
- **Two parallel tracks.** The **measurement track** (agent side) and the **truth track** (oracle + labeler) are built independently and converge only at the evaluation engine (Phase G). This is both a scheduling win and the enforcement of the non-circularity invariant.
- **Hard gates** (⚠️) block progress regardless of code readiness: the **independence guard** (built first), the **oracle acceptance gate**, the **Q1 novelty gate**, the **pilot gate**, and the **pre-registration gate**.
- **Test IDs** `U1–U15` and validation `V1–V8` refer to Oracle Design v1 §12–§13.

## Critical path and gates

```mermaid
flowchart LR
    classDef phase fill:#0E7C66,stroke:#0A5C4C,color:#FFFFFF;
    classDef gate fill:#E67E22,stroke:#B9651A,color:#FFFFFF;

    A["A: Foundations + guards"]:::phase
    B["B: Data substrate"]:::phase
    C["C: Instances + representations"]:::phase
    D["D: Agent (measurement)"]:::phase
    E["E: Oracle (truth)"]:::phase
    F["F: Labeler (truth)"]:::phase
    OG{"Oracle acceptance gate"}:::gate
    G["G: Eval + E1 end-to-end"]:::phase
    Q1{"Q1 novelty gate"}:::gate
    PG{"Pilot gate"}:::gate
    H["H: Pilot"]:::phase
    I["I: Predictor (E2)"]:::phase
    J["J: Stats + E3/E4/E6"]:::phase
    PRG{"Pre-registration gate"}:::gate
    K["K: Confirmatory run"]:::phase

    A --> B --> C
    C --> D
    C --> E --> OG
    A --> F
    E --> F
    D --> G
    OG --> G
    F --> G
    G --> Q1 --> PG --> H
    H --> I --> J --> PRG --> K
```

Track parallelism: after Phase C, **D (agent)** and **E+F (oracle+labeler)** proceed concurrently; they meet at **G**.

---

## Phase A — Foundations & Guards

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| A1 Scaffolding + config + schemas + run hashing | a no-op run that creates a content-hashed run dir and round-trips a record | — | same config → same hash; different config → different hash; record round-trip | infra (all E/H) |
| A2 Seed registry + version pinning + env lock | deterministic seed supplier; captured environment | A1 | same registry → identical seed sequence; determinism harness | reproducibility (all E) |
| A3 ⚠️ Independence guard | CI check failing on any agent→oracle/labeler dependency path | A1 | **U14**: forbidden import fails CI; clean tree passes | non-circularity (all H) |
| A4 Logging/provenance store | append-only record store with raw prompt/response snapshot fields | A1 | append-only enforced; raw snapshot retained; join key works | reproducibility (MR5) |

---

## Phase B — Data Substrate

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| B1 Dataset manager | load a real dataset to a uniform schema; content hash; metadata | A1 | deterministic hash; metadata + missingness correct | E0/E1/E6 |
| B2 Perturbation/memorization variants | semantics-preserving perturbed variant of a real dataset | B1 | semantic-preservation check on fixture | E6 (MR7/T6) |
| B3 Synthetic generator — core | synthetic dataset + planted-truth manifest (`a*` per instance) | A2 | manifest matches params; reproducible from seed | E0/E1 (**H1**) |
| B4 ⚠️ Synthetic generator — cells | corpus covering PD-agree, DC-agree, **DC-conflict** (misleading-name encoded categoricals; skew/missingness-dependent) | B3 | all three cells present; DC-conflict populated to target N; planted `a*/ρ/κ` self-consistent | E3 engine (**H1/H3**) |

> B4 builds the DC-conflict cell — the engine of H3 and the program's earliest testable critical-path risk. Its viability is confirmed empirically at the pilot (H1 below).

---

## Phase C — Instances & Representations (measurement track origin)

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| C1 Decision-type registry + `A_t` + applicability | canonical, parameter-frozen `A_t` per type with applicability filtering | B1 | **U1** enumeration; **U2** applicability (target-encoding/log/`\|A_t\|<2`) | E1/E3 (H1/H3) |
| C2 Instance generator | instance records `d=(t,f,D)` with provenance; entangled exclusions | C1, B1, B4 | admissibility enforced; entangled excluded; stable ids | E0/E1/E3 |
| C3 Representation builder L3 + L4 | deterministic `R_L3`, `R_L4` renderers | C2 | determinism; L4 strips names; evidence boundary correct | E1 (H1) |
| C4 Representation builder L0 + L1 + L2 | deterministic `R_L0/R_L1/R_L2` | C2 | fixed render-seed determinism; L2 has no records; L1 sample reproducible | E1 (H1) |

---

## Phase D — Agent Measurement Track

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| D1 Agent interface + one model adapter | query one model with `(d, R_ℓ)` → parsed decision + confidence, raw-snapshotted | C3/C4, A4 | parse robustness; raw retained; decision ∈ `A_t` or flagged | E1 (H1); feeds H4 |
| D2 Self-consistency sampling | `k`-sample elicitation + dispersion record | D1 | dispersion computed; seed-reproducible | E4 (H4, Q9) |
| D3 Confidence elicitation methods | config-switchable verbalized-probability (primary) + optional Likert | D1 | each method parses; maps to [0,1] | E4 (H4); E6 elicitation ablation |

---

## Phase E — Oracle (truth track) — built strictly per Oracle Design v1

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| E-1 Reference pipeline + decision application | apply a decision within `P_ref`, **train-fold-only fit** | C1, B1 | ⚠️ **U3 leakage guard (critical)**: full-data fit fails, train-only passes | correctness (all H) |
| E-2 Downstream procedure `𝔇` | compute `Q` for `(d,a)` over `S` seeds; fixed task/metric/family | E-1, A2 | **U4** determinism; **U5** degenerate fold; metric selection | correctness |
| E-3 τ implementation | acceptable set + determinacy from paired per-seed scores | E-2 | **U6** acceptable set on known-gap fixtures; **U7** determinacy; **U8** Holm multiplicity | correctness (Q3) |
| E-4 `a*` + record + caching | full real-arm oracle record + leaf cache | E-3, A4 | **U12** caching; record schema; **agent-independence** (record identical regardless of agent) | correctness (all H) |
| E-5 Synthetic verification path | synthetic-arm oracle with planted-truth self-check | E-2, B3 | **U9** synthetic round-trip (gate) | E0 + generator check (H1/H3) |
| E-6 Regime sensitivity | DC-sensitivity (counterfactual `E(d)` perturbations → `a*` flip) | E-4, B4 | **U10** flips for DC not PD; **U11** perturbation validity | E2/E3 (ρ→H2, conflict→H3) |
| E-7 ⚠️ Oracle acceptance battery | oracle "accepted" report | E-1…E-6 | **V2** leakage probe; **V1/V3/V8** gates; **V4** variance→τ params; **V5–V7** characterized; **U13/U15** | **blocks oracle use in all experiments** |

> E-1's leakage guard is the single highest-stakes test in the build: a leakage bug here silently inverts correctness for every hypothesis. E-7 is the gate that lets any experiment consume oracle output.

---

## Phase F — Labeler (truth track)

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| F1 Prior rule engine + expert ingestion | `a_prior` (schema-only) from rules + expert CSV ingestion | C2, A3 | rule outputs on fixtures; CSV join; **no agent import** (independence) | E3 (H3, Q5) |
| F2 Regime/conflict labels + reliability | `ρ/κ` labels + Cohen/Fleiss κ; reliability-floor gate | F1, E-6 | synthetic by-construction labels match; κ computed; floor gate | E0 (validation); ρ→H2, κ→H3 |

---

## Phase G — Evaluation + Minimal End-to-End (tracks converge)

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| G1 Evaluation engine — E1 metrics | T2 (sufficiency by level×type) + T3 (regime base rates) from records | D1, E-7, F2 | metrics correct on synthetic fixtures with known outcomes | E1 (**H1**) |
| G2 ⚠️ Experiment runner — E1 end-to-end | **E1 runs end-to-end on synthetic + one model, resumably; emits T2/T3** | G1 | resumability/idempotency (re-run skips done cells); dry-run; smoke produces tables | **PILOT GATE (H1 measurable)** |

---

## Q1 Gate ⚠️

Before the pilot or any confirmatory commitment, complete the **Q1 targeted novelty search** (Research Decisions Q1). Outcome does not need to be favorable (the H2/H4-led framing absorbs partial prior art), but it must be **done**. Not a code milestone; a research precondition placed here on the critical path.

---

## Phase H — Pilot

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| H1 Pilot execution + report | pilot report: instrument validity, **DC-conflict detectability**, effect sizes, oracle variance→τ params, confidence-signal stability, feature sanity | G2, Q1 gate | Prototype §15 success/abort criteria evaluated | E1(H1) + E3 slice(H3); closes Q3/Q9/Q11/Q13 |

> H1 is the soonest the central risk is testable: if agents do **not** over-rely on priors on clean planted DC-conflict instances, the program halts for review (do not patch). Its outputs (effect sizes, τ params, confidence choice, feature settings) feed the pre-registration.

---

## Phase I — Predictor & Features (E2)

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| I1 Feature extractor (φ, 5 families) | oracle-free `x(d)` vectors | C2, F2 | **oracle-free static check** (no `a*`/agent inputs); name–content inconsistency on fixture | E2 (H2, Q13) |
| I2 Regime predictor + L3-only ablation | `φ` AUROC/F1 under grouped-by-dataset CV | I1, H1 | grouped folds prevent dataset leakage; L3-only variant runs | E2 (H2) |
| I3 Cross-model transfer harness | train-M1/test-M2 transfer matrix data | I2, J2 | transfer eval on fixtures | E2 (**H2 transfer**) |

---

## Phase J — Statistics & Remaining Experiments

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| J1 Statistics module | mixed-effects logistic, McNemar, DeLong, bootstrap CIs, BH | G1 | validated against known fixtures/reference outputs | all H verdicts (Methodology §15) |
| J2 Multi-model + classical baselines | ≥3 families (incl. open-weight) + auto-sklearn-style/VoI/rule/random baselines | D1, H1 | each baseline emits decisions; versions pinned/snapshotted | E2(H2), novelty positioning (Q1/Q8) |
| J3 E3 conflict experiment | T5 + F5 data (prior over-reliance vs evidence-equipped baseline) | G1, E-6, F2 | over-reliance metric correct on conflict fixtures | E3 (**H3**) |
| J4 E4 calibration experiment | T6 + F6/F7 data (ECE, sufficiency-detector AUROC, risk–coverage) | D2/D3, G1 | calibration metrics correct on fixtures | E4 (**H4**) |
| J5 E6 robustness sweeps | T8/T9 + F8/F9 data (prompt, τ, elicitation, domain, memorization, seed, consistency) | G2, J1 | each sweep dimension runs one-factor-at-a-time | E6 (robustness of H1–H4) |

---

## Phase K — Confirmatory

| Milestone | Artifact | Depends on | Acceptance tests | Maps to |
|---|---|---|---|---|
| K1 ⚠️ Pre-registration export | frozen analysis plan, hypotheses, exclusions, serialized M-STAT spec → `prereg/` | H1, J1 | **serialized plan == executed plan** check | Q12 (all H integrity) |
| K2 Full confirmatory run | complete T0–T9, F0–F10, and H1–H4 verdicts | all of I, J, K1 | full re-derivation determinism; **coverage check (every H has a verdict)** | E0–E4, E6 → H1–H4 |

---

## Coverage Matrix (closure check)

| Target | Delivered by |
|---|---|
| **E0** corpus/ground-truth validation | B3, B4, C2, E-5, F2, (V1–V8 in E-7) |
| **E1** sufficiency ablation → **H1** | C3, C4, D1, E-7, G1, G2 |
| **E2** predictability/transfer → **H2** | I1, I2, I3, J2 |
| **E3** prior over-reliance → **H3** | B4, F1, F2, E-6, J3 |
| **E4** calibration → **H4** | D2, D3, J4 |
| **E6** robustness | B2, D3, J5 |
| **E5** active acquisition | **intentionally not built (Q10)** |
| Reproducibility / integrity | A1–A4, E-7, K1, K2 |

Every non-deferred experiment and every hypothesis is delivered; the non-circularity invariant is enforced from A3 onward; correctness cannot be consumed until the E-7 oracle gate; nothing confirmatory runs before the Q1, pilot, and pre-registration gates.

---

## Sequencing notes

- **Earliest meaningful artifact:** G2 (E1 on synthetic, one model) — the minimum that proves the instrument measures H1.
- **Parallelizable:** Phase D (agent) alongside Phases E+F (oracle+labeler) after Phase C; J2 multi-model can begin once D1 is stable.
- **Build-once, reuse:** per Oracle Design §1/§8, each instance's oracle record is computed once and reused across E1/E3/E4/E6 — schedule oracle runs as a shared upstream pass, not per-experiment.
- **Riskiest milestones, watch early:** E-1 (leakage guard) and B4→H1 (DC-conflict viability). Both are cheap to test and catastrophic if wrong; front-load their verification.

---

*End of Implementation Roadmap v1. Milestones are independently testable increments; gates (A3, E-7, Q1, pilot, K1) are non-negotiable. Versioned with a dated changelog; the research, methodology, experiments, and module designs remain governed by their frozen specifications.*
