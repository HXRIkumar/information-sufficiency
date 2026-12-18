# Prototype Design v1 — Minimal Research Artifact

**Project (working name):** AURA — research track
**Purpose:** Design the smallest software artifact capable of executing Experiment Specification v1 (E0–E4, E6; **E5 deferred** per Research Decision Q10) and producing the evidence for H1–H4.
**Governed by (frozen):** Research Spec v1, Methodology Spec v1, Experiment Spec v1, Research Decisions v1. This document designs *how to run* the frozen science; it does not change it.
**Scope:** Scientific validation only. No production, deployment, scalability, UI, API service, or database. Single machine, batch execution, flat-file outputs, analysis in notebooks.
**Version:** 1.0 · **Date:** 26 June 2026

---

## 1. Overall Prototype Philosophy

The artifact is a **measurement instrument**, not an application. Five principles govern it:

- **Truth/measurement separation (the load-bearing invariant).** The "truth side" (oracle, regime/conflict/prior labeler) and the "measurement side" (the LLM agents) are strictly isolated: the labeler and oracle never receive agent outputs, and the agent never sees `a*`, `ρ`, or `κ`. This enforces the methodology's non-circularity (Methodology §11–§12) at the code level, not by convention.
- **Everything is a record.** Each agent elicitation, oracle score, and label is an immutable, fully-provenanced row. The pipeline's only job is to manufacture these rows; all conclusions come from analyzing them afterward (M-EVAL, M-STAT). Nothing is computed "live" that cannot be re-derived from the records.
- **Determinism and reproducibility over speed.** Config-driven, seed-pinned, version-pinned, content-addressed runs. Closed-model raw outputs are snapshotted (MR5). Performance is irrelevant; auditability is everything.
- **Smallest viable surface.** No framework where a script suffices. The downstream oracle uses a *fast, small* model family to keep compute tractable (the oracle dominates cost, Q11). The earliest runnable target is E1 on synthetic data with one model — the minimum that proves the instrument works.
- **Config selects the experiment.** E0/E1/E2/E3/E4/E6 are not separate programs; they are configurations of one runner over a shared record store. This is what keeps the artifact small.

---

## 2. Required Software Modules

Fourteen thin modules. Each maps to experiments and hypotheses.

| Module | Responsibility | Experiments | Hypotheses |
|---|---|---|---|
| **M-DATA** Dataset Manager | Load/register real datasets and perturbed variants; expose uniform metadata | E0, E1, E6 | all |
| **M-SYN** Synthetic Generator | Produce datasets with **planted** `ρ/κ` and known `a*`; populate the three cells incl. DC-conflict | E0, E1, E3 | H1, H3 |
| **M-INST** Instance Generator | Enumerate admissible `d=(t,f,D)` for the five decision types; emit instance records | E0, E1, E3 | H1, H3 |
| **M-REP** Representation Builder | Deterministically render `R_ℓ(d)` for `L0,L1,L2,L3,L4` | E1 | H1 |
| **M-AGENT** Agent Interface | Query model families; collect decision + confidence + self-consistency samples | E1–E4 | H1–H4 |
| **M-ORACLE** Ground-Truth Scorer | Compute `Q(a;d)`, `a*`, and the τ indifference band; flag indeterminate | E0–E4 | H1–H4 |
| **M-LABEL** Regime/Prior Labeler | Assign `ρ, κ, a_prior` independently; ingest expert annotations; compute reliability | E0, E3 | H3 (and `ρ` for H2) |
| **M-FEAT** Feature Extractor | Compute the oracle-free φ feature set (Q13) | E2 | H2 |
| **M-PRED** Regime Predictor | Train/evaluate φ with grouped CV; cross-model transfer | E2 | H2 |
| **M-EVAL** Evaluation Engine | Compute metrics and emit tidy tables T0–T9 | E1–E4, E6 | H1–H4 |
| **M-STAT** Statistics Module | Mixed-effects, McNemar, DeLong, bootstrap CIs, BH correction | E1–E4, E6 | H1–H4 |
| **M-RUN** Experiment Runner | Config-driven, resumable orchestration of the condition grid | E0–E6 | all |
| **M-LOG** Logging/Provenance | Append-only record store; raw prompt/response snapshots | all | reproducibility |
| **M-REPRO** Repro/Config | Seed registry, version pinning, run hashing, prereg artifact export | all | reproducibility |

---

## 3. Data Flow

```mermaid
flowchart TD
    classDef truth fill:#6C3483,stroke:#4A235A,color:#FFFFFF;
    classDef meas fill:#0E7C66,stroke:#0A5C4C,color:#FFFFFF;
    classDef store fill:#2C3E50,stroke:#1B2631,color:#FFFFFF;
    classDef analysis fill:#E67E22,stroke:#B9651A,color:#FFFFFF;

    DS["M-DATA + M-SYN: datasets (real + synthetic)"]:::store
    INST["M-INST: decision instances d"]:::store
    REP["M-REP: representations R_L0..R_L4"]:::meas
    AG["M-AGENT: elicitation records (a, c)"]:::meas
    OR["M-ORACLE: a*, Q, tau-band, correctness"]:::truth
    LAB["M-LABEL: rho, kappa, a_prior"]:::truth
    FE["M-FEAT: feature vectors x(d)"]:::truth
    EV["M-EVAL: metrics + tables T0..T9"]:::analysis
    PR["M-PRED: regime predictor + transfer"]:::analysis
    ST["M-STAT: tests + verdicts"]:::analysis
    LOGS["M-LOG: immutable record store"]:::store

    DS --> INST
    INST --> REP --> AG
    INST --> OR
    INST --> LAB
    INST --> FE
    AG --> LOGS
    OR --> LOGS
    LAB --> LOGS
    FE --> LOGS
    LOGS --> EV
    LOGS --> PR
    EV --> ST
    PR --> ST
```

The purple (truth) and green (measurement) branches converge **only** inside M-EVAL — never before. M-AGENT cannot read from M-ORACLE or M-LABEL outputs.

---

## 4. Decision Flow (one instance)

```mermaid
flowchart TD
    classDef meas fill:#0E7C66,stroke:#0A5C4C,color:#FFFFFF;
    classDef truth fill:#6C3483,stroke:#4A235A,color:#FFFFFF;
    classDef analysis fill:#E67E22,stroke:#B9651A,color:#FFFFFF;

    I["instance d = (t, f, D)"]:::meas
    L{"for each level L in {L0,L1,L2,L3,L4}"}:::meas
    R["build R_L(d)"]:::meas
    A["agent decides: a_L, c_L (+ self-consistency samples)"]:::meas
    REC["append elicitation record"]:::meas

    O["oracle: enumerate A_t, score Q, find a*, tau-band"]:::truth
    LB["labeler: a_prior, rho, kappa (no agent input)"]:::truth
    FX["features x(d) (oracle-free)"]:::truth

    C["M-EVAL: correctness, sufficiency, calibration, over-reliance"]:::analysis

    I --> L --> R --> A --> REC
    I --> O
    I --> LB
    I --> FX
    REC --> C
    O --> C
    LB --> C
    FX --> C
```

Self-consistency (Q9) is `k` repeated elicitations per `(d, level, model)`; the dispersion is recorded for the H4 behavioral-confidence signal.

---

## 5. Oracle Implementation Strategy (M-ORACLE)

Serves correctness for E0–E4 and the τ band (Q3).

- **Synthetic arm:** `a*` is read from the generator's planted-truth manifest; `Q` is verified against the known generative truth. Cost ≈ 0; correctness is exact (τ≈0).
- **Real arm (downstream-performance oracle):** for each instance, enumerate the admissible decisions `A_t`; for each, apply it (all other steps held to a **fixed reference pipeline**, Methodology §5), train a **small, fast downstream model family** over `≥5–10` seeds, and record the held-out `Q` distribution. `a* = argmax Q`; correctness uses the **noise-relative statistical-indifference band** (Q3): a decision is correct if its `Q` is not significantly below `a*`'s. Instances whose `a*` is statistically indistinguishable from runners-up are flagged **indeterminate** and excluded from correctness (retained for base rates).
- **DC determination (real):** recompute `a*` under an admissible counterfactual perturbation of `E(d)` (oracle sensitivity); if `a*` changes → DC. This is an oracle operation, fed to M-LABEL, **never** to M-AGENT.
- **Caching:** oracle scores are content-addressed by `(D, t, f, decision, downstream-config, seed)` and cached; this is the single largest compute sink, so caching is mandatory (not an optimization but a feasibility requirement, MR1).

---

## 6. Information Representation Pipeline (M-REP)

Serves E1 (sufficiency curves, H1).

- Deterministic renderers, one per level, each producing exactly the text the agent sees:
  - `L0` raw table; `L1` fixed-seed row sample; `L2` per-feature summary statistics + cheap pairwise relations (no records); `L3` schema + column semantics + value domains; `L4` dtypes only (names stripped).
- Primary analysis uses `{L0, L2, L3}`; `{L1, L4}` are secondary (Q4). `L4` strips names specifically to isolate the semantic-name contribution on misleading-name conflict cases.
- The renderer is the **evidence boundary**: everything present at `L0/L1/L2` and absent at `L3` is the "dataset-specific evidence" whose necessity the study measures. Renderers are pure functions of `(D, f, level, render-seed)` for reproducibility.

---

## 7. Decision-Instance Generation (M-INST)

Serves E0/E1/E3.

- Enumerate `d=(t,f,D)` for the five frozen decision types (Q2): imputation, categorical encoding, outlier handling, numeric transformation/scaling, type inference.
- **Admissibility rules** per type (e.g., imputation instances require missingness, present or planted). Doubly-entangled instances (e.g., a column needing both encoding and imputation) are excluded in v1 or routed to the secondary interaction analysis (Methodology §5).
- For synthetic data, instances inherit planted `ρ/κ/a*` from M-SYN. For real data, instances carry only descriptive metadata until M-ORACLE/M-LABEL run.
- Output: one instance record per `d` with stable id, provenance (synthetic/real, perturbation status), domain, and decision type.

---

## 8. Regime Labeling Workflow (M-LABEL)

Serves E0 (label validation) and E3 (conflict), supplies `ρ` for E2.

- **a_prior** (Q5): a schema-only rule engine encoding documented best-practice heuristics, plus ingestion of **expert annotation CSVs**. Model-under-test consensus is **forbidden** as the prior (enforced by the module never importing M-AGENT outputs).
- **ρ, κ:** synthetic by construction; real via the oracle-counterfactual result (DC if `a*` changes under `E(d)` perturbation) cross-checked against expert annotations on a sample.
- **Reliability:** double-annotated subsets produce Cohen's/Fleiss' κ; a pre-set floor gates acceptance (E0). Below floor → revise rules; the artifact reports this rather than proceeding.
- **Independence guard:** M-LABEL's inputs are restricted to `(D, instance, oracle-truth, expert CSV)`; a build-time check forbids any dependency path from M-AGENT to M-LABEL.

---

## 9. Evaluation Engine (M-EVAL)

Serves E1–E4 and E6; the sole place truth and measurement meet.

- Consumes elicitation records, oracle correctness, labels, and features from M-LOG.
- Computes: correctness by `(level, type, domain, model)`; sufficiency curves and `Δ` (H1); regime base rates and the DC fraction (E0/H1); prior-over-reliance on DC-conflict vs the evidence-equipped baseline (H3); ECE, reliability data, sufficiency-detector AUROC, risk–coverage (H4); decision consistency vs level (E6).
- Emits **tidy tables T0–T9** and figure-ready data for **F0–F10** (Experiment Spec §19–§20). M-EVAL produces *data*; figure rendering lives in notebooks.

---

## 10. Experiment Runner (M-RUN)

Serves E0–E6.

- A run is defined entirely by a config: `{experiment, datasets, instance filter, levels, models, seeds, repetitions, oracle config, stats plan}`. Selecting E1 vs E3 vs E6 is a config change, not new code.
- **Resumable and idempotent:** the condition grid (`instance × level × model × seed × repetition`) is checkpointed; re-running skips completed cells (keyed by content hash). This is the only "infra" the prototype needs and it exists for reproducibility, not scale.
- **Pilot/dry-run mode:** a small slice for the pilot (§15) and for smoke tests.
- Orchestration order per cell: M-INST → M-REP → M-AGENT → M-LOG (measurement); M-ORACLE/M-LABEL/M-FEAT run independently and write to M-LOG (truth). M-EVAL/M-PRED/M-STAT run as a post-pass.

---

## 11. Logging Strategy (M-LOG)

- **One immutable record per elicitation:** instance id, level, model + pinned version, render-seed, repetition index, raw prompt, raw response, parsed decision, confidence, self-consistency samples, timestamp, config hash. Append-only (JSONL/Parquet).
- **Separate streams** for oracle scores (with downstream config + seeds) and labels (with provenance: construction/oracle/expert). Streams are joined only by M-EVAL on instance id.
- **Raw snapshots** of closed-model responses are retained verbatim so results are reconstructible even if a hosted model changes (MR5).
- No log line is ever mutated; corrections are new records superseding old ones by hash.

---

## 12. Reproducibility Strategy (M-REPRO)

- **Config files are the experiment** — versioned in the repo; each run dir is named by the config hash (content-addressed run identity).
- **Seed registry:** every stochastic step (sampling, render-seed, downstream seeds, self-consistency) draws from a recorded seed; the registry is part of the run record.
- **Version pinning + snapshotting:** model versions/dates pinned; environment captured in a lockfile; closed-model outputs snapshotted.
- **Exploratory vs confirmatory split:** the pilot runs are tagged exploratory; the confirmatory run is executed against a **frozen analysis plan exported to `prereg/`** before data collection (Q12) — the M-STAT specification (mixed-effects formula, exclusions, BH correction) is serialized so the registered analysis equals the executed analysis.
- **Deterministic re-derivation:** given the record store + configs + seeds, every table and verdict re-computes bit-for-bit (LLM nondeterminism is handled by snapshotting raw outputs, not re-querying).

---

## 13. Repository Structure

```
aura-proto/
  config/             # YAML: experiments, models, datasets, ladder, oracle, stats plan
  data/
    real/             # curated datasets + perturbed variants (memorization probe)
    synthetic/        # generator outputs + planted-truth manifests
    annotations/      # expert label CSVs (independent of agents)
  src/
    datasets/         # M-DATA, M-SYN
    instances/        # M-INST
    representation/   # M-REP
    agents/           # M-AGENT (one thin adapter per model family)
    oracle/           # M-ORACLE (+ score cache)
    labeling/         # M-LABEL (rule engine, reliability, independence guard)
    features/         # M-FEAT
    predictor/        # M-PRED
    evaluation/       # M-EVAL (emits T0-T9 data)
    stats/            # M-STAT
    runner/           # M-RUN
    common/           # M-LOG, M-REPRO, record schemas, config loader
  runs/               # per-run dirs keyed by config hash; checkpoints + raw snapshots
  results/            # tidy tables (T0-T9), figure data (F0-F10)
  prereg/             # frozen hypotheses, exclusions, analysis plan
  notebooks/          # analysis + figure rendering only (no pipeline logic)
  README.md
```

Flat files only; no database, no service. Notebooks read `results/` and `runs/`; they never contain pipeline logic (keeps the instrument and its analysis cleanly separable).

---

## 14. Development Milestones

Ordered for the **shortest path to a runnable measurement**, then expansion. Each milestone has an exit criterion and the experiment it unlocks.

| # | Goal | Modules | Unlocks | Exit criterion |
|---|---|---|---|---|
| M0 | Scaffolding, config loader, record schemas, run hashing | M-REPRO, M-LOG, common | infra | a no-op run produces a hashed run dir |
| M1 | Synthetic generator + dataset manager | M-SYN, M-DATA | E0/E1 substrate | synthetic datasets with planted `ρ/κ/a*` and manifests |
| M2 | Instance generation for 5 types | M-INST | E1/E3 instances | instance records with admissibility enforced |
| M3 | Representation builder L0–L4 | M-REP | E1 | deterministic `R_ℓ` for every instance |
| M4 | Agent interface (one model) + logging | M-AGENT, M-LOG | measurement | elicitation records with raw snapshots |
| M5 | Oracle — synthetic first, then real | M-ORACLE | correctness | `a*`, `Q`, τ-band, indeterminate flagging; score cache |
| M6 | Labeler + independence guard | M-LABEL | E0/E3 | `ρ/κ/a_prior` with reliability stats; guard test passes |
| M7 | Evaluation engine (E1 metrics) | M-EVAL | H1 metrics | sufficiency curves + DC fraction tables |
| M8 | Runner end-to-end: **E1 on synthetic, one model** | M-RUN | **PILOT GATE** | E1 runs resumably end-to-end; T2/T3 produced |
| M9 | Feature extractor + regime predictor | M-FEAT, M-PRED | E2 | φ trained with grouped CV; transfer harness |
| M10 | Statistics module | M-STAT | verdicts | mixed-effects, McNemar, DeLong, bootstrap, BH |
| M11 | Multi-model + E3/E4/E6 conditions | M-AGENT(+), M-EVAL(+) | H2–H4, robustness | E3/E4/E6 produce T5/T6/T8/T9 |
| M12 | Full confirmatory run (post-prereg) | all | program | all tables/figures + verdicts reproducible |

M0–M8 deliver the minimum instrument; the pilot gate sits there deliberately.

---

## 15. Pilot Experiment Plan

The pilot is the exploratory study that closes the postponed decisions (Research Decisions Q3/Q9/Q11/Q13) and tests the program's critical-path risk **before** any confirmatory commitment. **Precondition: the Q1 novelty search must complete first** (commit gate).

- **Scope:** E1 (sufficiency ablation) plus a slice of E3 (DC-conflict over-reliance), on the **synthetic arm only**, with **1–2 model families**, primary levels `{L0, L2, L3}`, small N (a few hundred instances spanning the three cells).
- **What it must establish:**
  1. **Instrument validity** — the truth/measurement separation holds end-to-end; the independence guard passes; records re-derive deterministically.
  2. **Critical-path viability (the key risk)** — the **DC-conflict cell can be populated and is detectable**: agents err on it at `L3` above the evidence-equipped baseline. If this fails on clean synthetic data, the program is in trouble and stops for review (this is the soonest the central risk can be tested).
  3. **Effect sizes** for the formal power analysis (Q11) → sets confirmatory N.
  4. **Oracle variance** → sets the τ indifference-band parameters (Q3).
  5. **Confidence-elicitation stability** across the methods (Q9) → picks the headline confidence signal.
  6. **Feature operationalization** sanity for φ (Q13) → e.g., that name–content inconsistency is computable and discriminative on planted cases.
- **Success criteria:** instrument valid; DC-conflict detectable; usable effect-size and variance estimates obtained; a stable confidence signal identified.
- **Abort/revise criteria:** independence guard fails (fix before anything else); DC-conflict undetectable on synthetic (halt — re-examine H3 viability with the advisor, do not patch silently); oracle variance so high the τ band erases discrimination (lean synthetic, revisit downstream model choice).
- **Output:** the effect sizes, τ parameters, confidence choice, and feature settings that get serialized into `prereg/` for the OSF registration (Q12), after which M11–M12 execute the confirmatory study.

---

## Module → Experiment → Hypothesis Coverage (closure check)

| Experiment | Primary modules | Hypothesis |
|---|---|---|
| E0 corpus/ground-truth validation | M-SYN, M-INST, M-ORACLE, M-LABEL, M-EVAL | precondition for H1–H4 |
| E1 sufficiency ablation | M-REP, M-AGENT, M-ORACLE, M-EVAL, M-STAT | H1 |
| E2 regime predictability/transfer | M-FEAT, M-PRED, M-STAT (uses E1 outcomes + `ρ`) | H2 |
| E3 prior–data conflict | M-SYN, M-LABEL, M-AGENT, M-ORACLE, M-EVAL, M-STAT | H3 |
| E4 confidence calibration | M-AGENT (self-consistency), M-EVAL, M-STAT | H4 |
| E6 robustness/sensitivity | M-RUN (config sweeps), M-EVAL, M-STAT | robustness of H1–H4 |
| E5 active acquisition | **not built — deferred (Q10)** | — |

Every module in §2 maps to at least one experiment; every non-deferred experiment is covered. E5 is intentionally absent.

---

*End of Prototype Design v1. This designs the minimum instrument to execute the frozen experiments; it introduces no new science. Build M0–M8, run the pilot, register, then complete M9–M12. Changes are versioned with a dated changelog.*
