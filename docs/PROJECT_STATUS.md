# Project Status — AURA prototype

_Last updated: 2026-07-02. Companion to `docs/PROJECT_INDEX.md` (the navigational map)
and `docs/checkpoints.md` (per-subsystem detail)._

**One-line state.** The confirmatory study executed (2026-07-03) with results
**ACCEPTED as final** (E1/E2 nulls in full; **E3/H4 confirmed**; **narrowed H3
replicated** — see `Confirmatory_Report_v1.md`). **Phase 6 Design is RATIFIED at
v1.1** (§A with two modifications: the two-condition stability rule and standby
contexts P11–P13) and the **prior-elicitation step is AUTHORIZED** (§B: ≈ $0.004
≤ $0.005, hard cap $0.25, pin `gpt-4o-mini-2024-07-18`) — Q-P6-1/Q-P6-2 RESOLVED.
The repository is on GitHub (`HXRIkumar/aura-research`, private) with LICENSE,
rewritten README, and CI (py 3.11–3.13). **Next:** repo hygiene phase, then the
**elicitation runner build under a separate Lead Investigator authorization**. The
next live step is the **Measured Prior Manifest**.

---

## Phase completion

| Phase | Scope | Status |
|---|---|---|
| 1 · Research Infrastructure | `common/` (schemas, seeds, hashing, logging, provenance, config) | ✅ complete, frozen |
| 2 · Data Foundation | `datasets/` (manager, synthetic generator, discoverable cells, perturb), `instances/` (registry, generator) | ✅ complete |
| 3 · Information Representation | `representation/` (L0–L4 builder, level metadata) | ✅ complete |
| 4 · Oracle & Ground-Truth | `oracle/` (leakage guard, downstream 𝔇, τ, scoring, OD-1 two views, verification, acceptance), `labeling/` (F1/F2) | ✅ complete (synthetic arm; real-arm `a_prior` wording deferred — Q-LABEL-1) |
| OD-1 · Downstream family strategy | heterogeneous {HistGB, LR}, two-view family-relative correctness, three-way determinacy | ✅ implemented + ratified |
| 5A · Agent harness | `agents/` (adapter contract, robust parser, OpenAI adapter, fixed prompt, smoke) | ✅ complete; **live path validated once** (Phase 5A live smoke) |
| 5B · Pilot plumbing (E1–E4) | `pilot/` (runner, self-consistency, oracle–agent join, metrics) | ✅ complete, **offline**, built to the join |
| Pilot approval docs | Ratification Packet v2 + Budget Specification | ✅ **§12 SIGNED** (2026-07-02) — Q-PILOT-1/2/3 resolved |
| End-to-end integration | real oracle + real labels + stub agent → join → metrics | ✅ proved + regression-tested + dry-run report |
| **Live pilot (executed)** | `evaluation/live_run.py` — gated, budget-guarded, validated | ✅ **RUN 2026-07-02**; reviewed — verdict **REFINE** (pilot accepted; H3 narrowed per §7) |
| Confirmatory design | `confirmatory/` suite + offline **D4 verification (SATISFIED)** + design packet | ✅ **RATIFIED** (§13, 2026-07-03; Q-CONF-1 resolved) |
| §9 analysis module (Q12) | `stats/confirmatory.py` — pre-registered E1–E3 + Holm + secondaries | ✅ built & offline-tested **before** the live run |
| **Confirmatory study (executed)** | `evaluation/confirmatory_run.py` — gated, capped, incremental persistence | ✅ **RUN 2026-07-03** — all stop conditions passed; E1/E2 null, **E3/H4 rejected null**, narrowed H3 replicated; see `Confirmatory_Report_v1.md`; **awaiting review** |
| Phase 6 design | `decisions/Phase6_Design_v1.md` — A1 prior-elicitation protocol, own-prior cells, E1′, digestibility finding, path to paper | ✅ **RATIFIED v1.1** (§A with modifications) + **§B AUTHORIZED** (2026-07-03) |
| 6 · Build + run + paper | prior-elicitation runner (**separate authorization pending**), own-prior cells, E1′ replication, φ predictor (Q13), paper draft | ⛔ **not started** — runner build awaits its own Lead Investigator authorization after repo hygiene |

---

## What is built and green

- **Source:** `src/aura_proto/` — common, datasets, instances, representation, oracle,
  labeling, agents, pilot, and **`evaluation/` (the Phase 5 G1 experiment engine)**;
  features/predictor/stats remain placeholders for post-pilot work.
- **Tests:** **340 passing, 1 skipped** (the Phase 5A live test skips cleanly without a
  key). Includes: leakage guard, OD-1 two-view scoring, synthetic round-trip, the
  bidirectional independence guard (truth ↛ agents, agents ↛ truth, **pilot ↛
  oracle/labeling**), the pilot unit tests (elicitation/runner/join/metrics/report), the
  **experiment-engine gate guard** and the **real-oracle end-to-end offline rehearsal**
  (`tests/evaluation/test_engine.py`).
- **Lint/format:** `ruff check` + `ruff format --check` clean.
- **Invariants intact:** truth/measurement separation (bidirectional; the engine is a
  neutral coordinator that runs each side independently and joins only their records);
  leakage guard untouched; `TauConfig` placeholder (`calibrated=False`, synthetic δ≈0) —
  no τ values set; no schema change for the pilot (reused `ElicitationRecord`).
- **Live run is gated in code:** `evaluation.run_pilot_session` **refuses** (raises
  `PilotGateError`, spends nothing) until a `PilotAuthorization` clears Q-PILOT-1/2/3.
- **Release tags:** `v0.4-oracle-complete` → `v0.5-synthetic-discoverable` →
  `v0.7-pilot-plumbing` → `v0.7.1-pilot-approval-docs` → `v0.7.2-offline-integration`.

---

## The three gates to the live pilot — ✅ ALL CLEARED (2026-07-02)

These research decisions were reserved for the human and were **made by the Lead
Investigator on 2026-07-02** (never auto-decided):

- [x] **Q-PILOT-1 — thresholds ratified.** §12 of
  `docs/decisions/Pilot_Ratification_Packet_v2.md` signed (Hari K, 2026-07-02):
  APPROVE, with the §11 integrity acknowledgments.
- [x] **Q-PILOT-2 — model pinned.** `gpt-4o-mini-2024-07-18` (fallback `gpt-4o-mini`);
  the pinned snapshot was available and was used — recorded in provenance and the
  Pilot Report. **H2 stays out of scope** (Q8 open-weight lineages — N13).
- [x] **Q-PILOT-3 — envelope fixed.** 3 cells × {L0, L2, L3} × K = 2, k = 5 sampling;
  **hard cap $3.00** (enforced in code per call); actual spend **$0.016672**.

Still pilot-deferred (a *confirmatory-design* decision, informed by the pilot's
variance data): **Q-4B-1** — τ band `(α, δ)` calibration (`Pilot_Report_v1.md` §2/§7).

---

## How the pilot runs (recipe — EXECUTED 2026-07-02)

The authorized run was executed via the committed routine
`python -m aura_proto.evaluation.live_run` (plan estimate → leakage pre-flight → model
probe → gated, budget-guarded session → stop-condition validation → SHA-256-manifested
artifacts in `runs/pilot_live_2026-07-02/`). The generic engine-level recipe below
remains valid for future authorized runs:

```text
# 1. Secrets + deps (Phase 5A; key only from the environment)
cp .env.example .env        # paste the real key; set AURA_OPENAI_MODEL to the pinned snapshot
pip install -e ".[agents]"

# 2. ONE gated call runs elicit + oracle + labels + join + metrics.
#    It REFUSES (PilotGateError, nothing spent) unless the authorization clears all
#    three gates — so the human's decisions are enforced in code, not just documented.
from aura_proto.agents.openai_adapter import OpenAIAdapter
from aura_proto.common.logging_store import RecordStore
from aura_proto.evaluation import PilotAuthorization, run_pilot_session

result = run_pilot_session(
    OpenAIAdapter(),
    authorization=PilotAuthorization(
        thresholds_ratified=True,          # Q-PILOT-1 (advisor signed)
        model_pinned="<dated snapshot>",   # Q-PILOT-2
        budget_cap_usd=<confirmed cap>,    # Q-PILOT-3
    ),
    store=RecordStore("runs/pilot/elicitations.jsonl"),
    max_instances=N, k_samples=K,
)
# result.summary  -> JSON-able E4 metrics (accuracy-by-level, over-reliance, determinacy...)
# result.joined   -> per-evaluation records under both OD-1 views

# 3. Interpret result.summary AGAINST the ratified Pilot Spec §6–§8 thresholds (human/advisor)
```

(`run_offline_rehearsal(...)` is the same flow with a stub adapter and no gate — it is
what the integration test and `docs/Pilot_Dry_Run_Report_v1.md` exercise.)

The offline dry-run of steps 3–4 (with a stub at step 2) is captured in
`docs/Pilot_Dry_Run_Report_v1.md` and locked by the integration test.

---

## After the pilot (Phase 6 — awaiting the review verdict; deliberately not started)

- **Confirmatory statistics (Q12 / N14):** mixed-effects, McNemar, DeLong, bootstrap —
  require the reviewed/ratified confirmatory design (pilot variance data now exists).
- **φ regime predictor (Q13 / N15):** predicts regime/determinacy from cheap features —
  post-pilot; the join already exposes its natural label inputs.
- **Real-data arm:** needs real datasets + the deferred real-arm `a_prior` rule wording
  (Q-LABEL-1) and τ calibration (Q-4B-1).

The 2026-07-02 authorization ordered an immediate stop after the pilot: none of these
begins until the Lead Investigator reviews `Pilot_Report_v1.md` and issues the next
go / refine / redirect decision against the pre-committed §5–§7 criteria.
