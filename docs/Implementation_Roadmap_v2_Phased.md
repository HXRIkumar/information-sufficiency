# Implementation Roadmap v2 — Phased Execution

**Project (working name):** AURA — research track
**Purpose:** Re-organize the ~30 milestones of Implementation Roadmap v1 into **six coherent implementation phases**, each producing a complete, testable subsystem. This reduces orchestration overhead and gives Claude Code enough context to finish a subsystem in one cycle.
**Constraint:** This is an *execution-strategy* change only. The research, hypotheses, methodology, architecture, module designs, and milestones are unchanged — only their grouping and order. Every roadmap-v1 milestone is preserved and mapped (see the coverage table at the end).
**Version:** 2.0 · **Date:** 26 June 2026

## Phase map

```mermaid
flowchart LR
    classDef done fill:#2C3E50,stroke:#1B2631,color:#FFFFFF;
    classDef phase fill:#0E7C66,stroke:#0A5C4C,color:#FFFFFF;
    classDef gate fill:#E67E22,stroke:#B9651A,color:#FFFFFF;

    P1["Phase 1: Research Infrastructure (DONE)"]:::done
    P2["Phase 2: Data Foundation"]:::phase
    P3["Phase 3: Information Representation"]:::phase
    P4["Phase 4: Oracle and Ground-Truth"]:::phase
    OG{"Oracle acceptance gate"}:::gate
    P5["Phase 5: Agent and Experiment Engine"]:::phase
    Q1{"Q1 novelty gate + pilot gate"}:::gate
    P6["Phase 6: Predictor, Confirmatory and Completion"]:::phase
    PRG{"Pre-registration gate"}:::gate

    P1 --> P2
    P2 --> P3
    P2 --> P4 --> OG
    P3 --> P5
    OG --> P5
    P5 --> Q1 --> P6 --> PRG
```

Phases 3 and 4 both depend only on Phase 2 and may be built in parallel (the representation/measurement track and the oracle+labeler/truth track); they converge at Phase 5.

---

## Phase 1 — Research Infrastructure ✅ (complete, frozen)

1. **Objective.** The reproducible foundation: packaging, CI, testing, config, seeds, logging/provenance, run hashing, common schemas, and the truth/measurement independence guard.
2. **Included milestones.** A1, A2, A3, A4.
3. **Dependencies.** None.
4. **Deliverables.** `aura_proto.common` (config, seeds, hashing, logging_store, provenance, run_context, schemas); CI; independence guard. Tag `v0.1-research-foundation`.
5. **Acceptance criteria.** Met — ruff + format clean, all tests pass, guard fails on a forbidden import.
6. **Unit testing.** Done (config, seeds, hashing, schemas, logging/run-context, independence guard).
7. **Risks.** None outstanding.
8. **Repository changes.** `src/aura_proto/common/**`, `tests/**`, project config — delivered.
9. **Complexity.** Low–Medium (delivered).
10. **Definition of Done.** ✅ Frozen.

---

## Phase 2 — Data Foundation

1. **Objective.** A complete, testable data subsystem: register/validate/version datasets, generate reproducible synthetic datasets covering the three regime cells, define the frozen decision taxonomy, and deterministically enumerate decision instances. No oracle, no agents, no real datasets.
2. **Included milestones.** B1 (Dataset Manager), B2 (perturbation/memorization-probe *transform infrastructure*; real-data application deferred), B3 (Synthetic Generator core), B4 (synthetic cell generation: PD-agree, DC-agree, DC-conflict, with planted manifest), C1 (Decision Type Registry + `A_t` + applicability), C2 (Decision Instance Generator).
3. **Dependencies.** Phase 1 (`common`).
4. **Deliverables.** `datasets/` (manager + synthetic generator + cells) and `instances/` (decision registry + instance generator). End-to-end demo: **one synthetic dataset → generated decision instances (as `InstanceRecord`) carrying planted regime/conflict/known-correct labels**.
5. **Acceptance criteria.** A synthetic dataset is generated reproducibly (same seed ⇒ identical bytes/content hash); the three cells are produced with the identities `conflict ⟹ DC` and `PD ⟹ agree` enforced; the registry returns exactly the frozen five types and their canonical `A_t`; instance generation is deterministic and integrates manager + generator + registry; `|A_t| < 2` instances are marked non-comparative.
6. **Unit testing.** Per module: dataset registration/validation/versioning; generator reproducibility + parameter validation; cell-identity invariants + manifest integrity; registry enumeration/applicability (target-encoding-needs-target, log-positivity, non-comparative); instance determinism + cross-component integration + stable IDs.
7. **Risks.** Over-building the generator (kept minimal); accidentally embedding oracle/correctness logic in the manifest (planting only — no scoring); manifest schema later proving insufficient (mitigate: additive schema, `extra="forbid"`).
8. **Repository changes.** New: `src/aura_proto/datasets/{manager,synthetic}.py`, `src/aura_proto/instances/{decisions,generator}.py`, possible additions to `common/schemas.py` (synthetic manifest fields); `tests/datasets/**`, `tests/instances/**`.
9. **Complexity.** Medium (~1–2 weeks). The generator/cell design carries the load.
10. **Definition of Done.** Demo runs; all new + existing tests pass; ruff + format clean; no oracle/agent code; independence guard still passes.

---

## Phase 3 — Information Representation

1. **Objective.** A deterministic representation subsystem turning a dataset/instance into the agent-facing views at every information level L0–L4, with the evidence boundary made explicit.
2. **Included milestones.** C3 (representation builder L3 + L4), C4 (representation builder L0 + L1 + L2).
3. **Dependencies.** Phase 2 (datasets + instances). (Parallelizable with Phase 4.)
4. **Deliverables.** `representation/` rendering `R_L0..R_L4` for any instance; a serialization of exactly what the agent will see; level metadata (which evidence each level exposes/withholds).
5. **Acceptance criteria.** Each level renders deterministically (fixed render-seed); L2 contains no individual records; L3 carries schema+semantics; L4 strips names; L1 sample is reproducible; primary `{L0,L2,L3}` and secondary `{L1,L4}` are distinguishable; the builder is a pure function of `(dataset, feature, level, seed)`.
6. **Unit testing.** Determinism per level; record-absence at L2; name-stripping at L4; L1 sample reproducibility; evidence-boundary assertions (info present at L0/L2 and absent at L3); serialization round-trip.
7. **Risks.** L1/L2 non-nesting handled incorrectly (treat as partial order, render/report separately); leaking raw records into L2/L3 (explicit assertions).
8. **Repository changes.** New: `src/aura_proto/representation/builder.py` (+ helpers); `tests/representation/**`.
9. **Complexity.** Medium (~1 week).
10. **Definition of Done.** All five levels render deterministically for the Phase 2 demo instance; tests + lint + format pass; no agent/oracle dependency; guard passes.

---

## Phase 4 — Oracle & Ground-Truth System

1. **Objective.** The truth subsystem: the correctness-defining oracle (Oracle Design v1 in full) plus the independent regime/conflict/prior labeler. *The heart of the program.* (Placement note: the labeler F1/F2 is grouped here because it is truth-side and feeds the same evaluation join as the oracle.)
2. **Included milestones.** E-1 (P_ref + decision application, train-fold-only), E-2 (downstream procedure 𝔇), E-3 (τ indifference test), E-4 (a* + record + caching), E-5 (synthetic verification path), E-6 (regime sensitivity), E-7 (oracle acceptance battery V1–V8); F1 (prior rule engine + expert ingestion), F2 (regime/conflict labels + reliability).
3. **Dependencies.** Phase 2 (datasets, instances, decision registry/`A_t`). Independent of Phase 3.
4. **Deliverables.** `oracle/` producing the oracle record (`Q̂`, `a*`, acceptable set, correctness, determinacy, regime-sensitivity) and `labeling/` producing `a_prior/ρ/κ` with reliability stats; the oracle-cache; an oracle **acceptance report**.
5. **Acceptance criteria.** ⚠️ **Oracle acceptance gate**: U-tests U1–U15 and validations V1–V3, V8 pass (esp. **U3/V2 leakage guard** and **U9 synthetic round-trip**), V4–V7 characterized; oracle output is agent- and level-independent and cached; labeler imports no agent code and never receives agent outputs; reliability floor met or protocol flagged.
6. **Unit testing.** All Oracle Design v1 §13 U-tests; leakage probe; τ acceptable-set/determinacy/Holm; synthetic round-trip; DC-sensitivity flips for DC not PD; cache key stability; failure handling (no silent drops); labeler independence + κ reliability.
7. **Risks.** Internal leakage silently inverting correctness (the single highest-stakes risk — guarded by U3/V2); oracle compute cost (mandatory caching); high oracle variance erasing the τ band (characterize in V4; lean synthetic); circular labeling (independence enforced).
8. **Repository changes.** New: `src/aura_proto/oracle/**`, `src/aura_proto/labeling/**`, additions to `common/schemas.py` (oracle/label record schemas); `tests/oracle/**`, `tests/labeling/**`.
9. **Complexity.** High–Very High (~2 weeks). Most gated phase.
10. **Definition of Done.** Oracle acceptance gate passed; correctness reproducible; labeler validated; lint/format/tests green; guard passes. **No experiment may consume oracle output before this DoD.**

---

## Phase 5 — Agent & Experiment Engine

1. **Objective.** Bring the measurement and truth tracks together into a runnable experiment engine, get **E1 running end-to-end**, run the **pilot**, then complete the E3/E4/E6 conditions and the statistics that turn records into verdicts.
2. **Included milestones.** D1 (agent interface + one model adapter), D2 (self-consistency), D3 (confidence elicitation methods), G1 (evaluation engine — E1 metrics), G2 (experiment runner — E1 end-to-end), **Q1 novelty gate**, H1 (pilot), J1 (statistics module), J2 (multi-model + classical baselines), J3 (E3 conflict), J4 (E4 calibration), J5 (E6 robustness).
3. **Dependencies.** Phase 3 (representations, for the agent) and Phase 4 (oracle + labeler, for correctness/labels) — the convergence point.
4. **Deliverables.** `agents/`, `runner/`, `evaluation/`, `stats/`; E1 end-to-end on synthetic + ≥1 model producing T2/T3; a **pilot report**; T5/T6/T8/T9 for E3/E4/E6; statistical verdicts for H1, H3, H4 (with robustness).
5. **Acceptance criteria.** ⚠️ **Q1 gate** complete before scaling; ⚠️ **pilot gate**: E1 runs resumably end-to-end and the **DC-conflict effect is detectable on synthetic** (else halt); evaluation/stats reproduce tables and verdicts; multi-model + baselines run; H1/H3/H4 verdicts produced with effect sizes and multiplicity correction.
6. **Unit testing.** Agent parse robustness + raw-snapshot logging; self-consistency dispersion; elicitation methods → [0,1]; E1 metric correctness on fixtures; runner resumability/idempotency; stats vs known fixtures (mixed-effects, McNemar, DeLong, bootstrap, BH); E3 over-reliance and E4 calibration metrics on fixtures; E6 one-factor-at-a-time sweeps.
7. **Risks.** Pilot reveals DC-conflict undetectable (halt-and-review — do not patch); confidence-elicitation fragility (gated by E6 elicitation ablation before trusting H4); closed-model version drift (snapshot raw outputs); compute (oracle precomputed once, reused).
8. **Repository changes.** New: `src/aura_proto/agents/**`, `runner/**`, `evaluation/**`, `stats/**`; `prereg/` pilot tag; `tests/**` for each.
9. **Complexity.** Very High (~2 weeks). Largest phase; the tracks meet here.
10. **Definition of Done.** E1 end-to-end reproducible; pilot report delivered and pilot gate passed; E3/E4/E6 produce their tables; H1/H3/H4 verdicts computed; lint/format/tests green; guard passes.

---

## Phase 6 — Predictor, Confirmatory Run & Research Completion

1. **Objective.** Deliver the load-bearing H2 result (regime predictability + cross-model transfer), then pre-register and execute the confirmatory study, and assemble paper-ready artifacts and the reproducibility package.
2. **Included milestones.** I1 (feature extractor, oracle-free), I2 (regime predictor + L3-only ablation), I3 (cross-model transfer), K1 (pre-registration export), K2 (full confirmatory run); plus figures/tables assembly and the reproducibility package.
3. **Dependencies.** Phase 5 (pilot outcomes, multi-model, E1 ablation outcomes) and Phase 4 (ρ labels).
4. **Deliverables.** `features/`, `predictor/`; the regime predictor with grouped CV + transfer matrix (H2); the pre-registration bundle in `prereg/`; the full confirmatory results (T0–T9, F0–F10) and verdicts for H1–H4; a reproducibility package.
5. **Acceptance criteria.** ⚠️ **Pre-registration gate**: serialized analysis plan == executed plan before the confirmatory run; φ AUROC beats baseline (DeLong) with above-chance transfer across ≥2 families (H2 verdict); every hypothesis has a verdict; full results re-derive deterministically.
6. **Unit testing.** Feature extractor oracle-free static check + name–content inconsistency on fixtures; predictor grouped-CV (no dataset leakage) + L3-only ablation; transfer harness; prereg serialize/equality check; confirmatory coverage check (every H → a verdict) + end-to-end determinism.
7. **Risks.** H2 non-transfer (report as the weaker cautionary result, per RS v1 §15 — do not patch); feature leakage (oracle-free guard + grouped CV); confirmatory cost (reuse cached oracle/records).
8. **Repository changes.** New: `src/aura_proto/features/**`, `predictor/**`; `prereg/**`, `results/**`, `notebooks/**` (figure/table rendering only); `tests/**`.
9. **Complexity.** High (~1.5–2 weeks).
10. **Definition of Done.** H2 delivered; pre-registration gate passed; confirmatory run reproducible with all tables/figures and H1–H4 verdicts; lint/format/tests green; guard passes; reproducibility package complete.

---

## Milestone coverage (traceability — nothing dropped)

| Roadmap v1 | Phase | Roadmap v1 | Phase |
|---|---|---|---|
| A1–A4 | 1 ✅ | E-1…E-7 | 4 |
| B1, B2 | 2 | F1, F2 | 4 |
| B3, B4 | 2 | G1, G2 | 5 |
| C1, C2 | 2 | Q1 gate, H1 (pilot) | 5 |
| C3, C4 | 3 | J1–J5 | 5 |
| (oracle gate) | end of 4 | I1–I3 | 6 |
| (pilot gate) | within 5 | K1, K2 | 6 |
| (prereg gate) | within 6 | E5 (active acquisition) | **not built (Q10)** |

All A1–K2 milestones and all gates are accounted for; the only roadmap item intentionally absent is E5, deferred by Research Decision Q10.

---

*End of Implementation Roadmap v2 (phased). Execution order and grouping only; research, methodology, experiments, and module designs remain governed by their frozen specifications. The per-phase Definition of Done and the four gates (oracle acceptance, Q1 novelty, pilot, pre-registration) are non-negotiable.*
