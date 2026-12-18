# Versioned Research Decisions — Index & Changelog

Numbered, versioned research decisions that amend the frozen specifications by
dated cross-reference (never by rewriting frozen bodies). The base decisions live
in `../Research_Decisions_v1.md`; entries here record post-freeze versioned
decisions.

## Changelog

- **2026-07-03 — Phase 6 Design v1.1 RATIFIED WITH MODIFICATIONS (§A) + prior-elicitation AUTHORIZED (§B).**
  §A signed (Hari K): ratified with two §2 modifications, recorded in place —
  (1) **strengthened stability rule**: a prior is stable only if the K_prior = 3
  temperature-0 passes are unanimous **and** the k = 10 temperature-1 sampling pass
  has mode agreement ≥ 8/10 (frozen; no post-hoc adjustment); (2) **standby contexts
  P11–P13** (imputation `latency_ms`, encoding `region_id`, outlier `payment_value`)
  declared now, elicited only if a decision type lacks a stable prior, same protocol
  and rule, "standby-invoked" flag in the frozen manifest. All else as written,
  including the §6 path-to-paper mapping. §B signed: elicitation authorized —
  ≈ $0.004 (≤ ≈ $0.005 with standby), **hard cap $0.25**, pin
  `gpt-4o-mini-2024-07-18`. **Q-P6-1 and Q-P6-2 resolved.** The runner build/run is a
  separate later authorization.
- **2026-07-03 — Confirmatory results ACCEPTED as final; OD-1 Amendment A1 (D5) recorded.**
  Lead Investigator review of `../Confirmatory_Report_v1.md`: E1/E2 nulls accepted and
  reported in full (no reanalysis, no methodology change); E3 (H4) and the narrowed H3
  replication accepted as the round's positive findings; the neutral-prior gradient
  stays exploratory until replicated under pre-registration. **Q-CONF-2 ruling —
  OD-1 D5 is amended (A1):** prior-elicitation-based conflict construction is
  **PERMITTED**, subject to: (1) the agent's prior is measured **once**, in a
  dedicated elicitation step, and **frozen**; (2) conflict cells are then designed
  against that measured prior with **no further iteration informed by agent
  behavior**; (3) the confirmatory claim is reworded to **over-reliance on the
  agent's own prior**; (4) this round's nulls are **reported alongside** any Phase 6
  result. D5's ban on agent-informed tuning otherwise stands; oracle-only
  verification (round-trip, D4) remains permitted as before. Governs Phase 6 design
  (`Phase6_Design_v1.md`).
- **2026-07-03 — Confirmatory Study Design v1 RATIFIED.** §13 signed by the Lead
  Investigator: design as written; hard cap $5.00 / target $1.50; model pin
  `gpt-4o-mini-2024-07-18` (fallback `gpt-4o-mini`); τ ratified (synthetic arm
  α = 0.05, δ = 0); H3 branch acknowledged. **Q-CONF-1 resolved**; confirmatory
  execution authorized in the ratified order.
- **2026-07-02 — Confirmatory Study Design v1 drafted (post-REFINE).** After the pilot
  review verdict (REFINE), the refined confirmatory design was drafted
  (`Confirmatory_Study_Design_v1.md`): six-family suite with **OD-1 D4 verified
  offline** (informative-missingness + datetime traps realized under the tree-only
  primary view, 2/2 replicates; K=40 encoding variant rejected for failing round-trip),
  sizing/budget envelope (≈ $0.79 est., proposed $5.00 cap), τ proposal, and a
  pre-registered analysis plan. **Awaits Q-CONF-1 (§13 signature); authorizes nothing.**
- **2026-07-02 — Pilot execution AUTHORIZED.** §12 of `Pilot_Ratification_Packet_v2`
  signed by the Lead Investigator (APPROVE, with the §11 integrity acknowledgments);
  **Q-PILOT-1 resolved**. The same authorization pins the pilot model
  `gpt-4o-mini-2024-07-18` (fallback `gpt-4o-mini`; **Q-PILOT-2**) and fixes the budget
  envelope (hard cap USD $3.00, K = 2 independent runs; **Q-PILOT-3**).
- **2026-06-30 — Pilot governance wording adapted for independent research.**
  `Pilot_Ratification_Packet_v2` replaces external-advisor sign-off with Lead
  Investigator authorization (§12) and adds a Research Integrity Statement (§11).
  This changes only *who* authorizes execution; hypotheses, methodology, thresholds,
  and every research decision are unchanged from the frozen Pilot Study Specification
  v1. Q-PILOT-1 resolves only when §12 is signed (see `../questions.md`).
- **2026-06-27 — OD-1 frozen** (supersedes the prior downstream-family choice
  HistGB + RandomForest; resolves Q-4B-5, Q-4B-6). Heterogeneous downstream family
  set (HistGradientBoosting + L2-LR-in-fixed-harness; RandomForest demoted to an
  optional probe) and family-relative oracle correctness with a three-way
  determinacy taxonomy. See [OD-1.md](OD-1.md). *Does not alter Research Decision
  Q8 "Model Families" (the agent LLM model set) — naming collision logged as Q-DOC-1
  in `../questions.md`.*

## Decisions

| ID | Title | Date | Status |
|---|---|---|---|
| [OD-1](OD-1.md) | Downstream Model-Family Strategy and Oracle Correctness Policy | 2026-06-27 | Frozen (pending lead review/tag) |
