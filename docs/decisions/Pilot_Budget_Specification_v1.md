# Pilot Budget Specification v1

**Project (working name):** AURA — research track
**Purpose:** Fix a concrete, conservative first-run size and a hard budget ceiling for the pilot.
**Source of truth:** Pilot Study Specification v1 (frozen), §4 sample envelope and §11 data-capture.
**Resolves:** Q-PILOT-3 (sample size N and budget ceiling) once the lead confirms the `[VERIFY]` pricing/token fields and signs §10.
**Date:** 2026-06-30 · **Status:** Awaiting lead confirmation of `[VERIFY]` fields.

> **Integrity note on numbers.** This document gives a transparent **cost model**, not a fabricated dollar total. Token-per-call sizes and current OpenAI per-token prices cannot be verified from within the authoring environment; they are marked `[VERIFY]` and must be confirmed against the live pricing page and a real measured call **before** any spend. Every derived figure is shown as a formula so the lead can recompute it from the verified inputs.

## 1 · Objective of the pilot (what the budget buys)

Not statistical significance. The pilot buys: **feasibility** (the live pipeline runs end-to-end at scale), **pipeline validation** (parse rates, reliable oracle–agent joins), **variance estimation** (oracle and elicitation variance → τ calibration, Q-4B-1/V4), and **effect-size estimation** (to power the confirmatory study, Q11). A pilot of this size cannot and will not establish confirmatory results; it sizes and de-risks the real study.

## 2 · Recommended initial pilot size (small but informative)

Conservative first run, deliberately below the Pilot Spec §4 confirmatory envelope (~300–500 instances/cell) because the pilot's job is to *estimate*, not to *power*:

| Parameter | Recommended | Rationale |
|---|---|---|
| Datasets (synthetic) | **3–5 generated datasets** | enough seed variation to see between-dataset spread without confirmatory N |
| Cells | **3** (PD-agree, DC-agree, DC-conflict) | the frozen cell suite; DC-conflict over-sampled |
| Decision instances per cell | **~30–50** | small-sample variance estimate; well under confirmatory N; enough to see a gross effect or its absence |
| Information levels | **{L0, L2, L3}** (3) | the primary contrast (RD Q4); L1/L4 only if cheap |
| Decision repetitions (K_decision) | **3** | minimal replication for stability |
| Self-consistency samples (K_sample) | **5** | dispersion estimate per instance (A-PILOT-1) |

**Total decision instances:** `D = instances_per_cell × cells` (e.g. 40 × 3 = **120**).

## 3 · Estimated API calls (formula, then worked example)

Each (instance × level) needs one decision pass plus a sampling pass:

```
calls_per_instance_level = K_decision + K_sample          (e.g. 3 + 5 = 8)
total_calls = D × |levels| × calls_per_instance_level
            = 120 × 3 × 8
            = 2,880 calls          (worked example; recompute from §2 choices)
```

A **smaller smoke-of-the-pilot** first (strongly recommended): run **D = 9** (3 instances × 3 cells) × 3 levels × 8 = **216 calls** to validate the live pipeline end-to-end before the full ~2,880. This catches parse/format/rate problems for a trivial cost.

## 4 · Cost model (verify the inputs, then compute)

```
avg_input_tokens_per_call   = [VERIFY by measuring one real call; estimate ~800–1,500
                               incl. fixed prompt + L0/L2/L3 representation text]
avg_output_tokens_per_call  = [VERIFY; estimate ~50–150 for a JSON decision+confidence]
price_input_per_1M_tokens   = [VERIFY against current OpenAI pricing for the pinned model]
price_output_per_1M_tokens  = [VERIFY]

cost_per_call = (avg_input_tokens/1e6 × price_input) + (avg_output_tokens/1e6 × price_output)
total_cost    = total_calls × cost_per_call
```

**Worked example with placeholder rates (NOT real — replace before spending):**
with 2,880 calls, ~1,200 input + ~100 output tokens/call, and *illustrative* rates,
`total_cost ≈ 2,880 × cost_per_call`. **Do not treat any number here as the actual bill** — fill the `[VERIFY]` fields and recompute. The point of the model is that the cost scales linearly with `total_calls`, so the budget cap (§7) is the real control.

## 5 · Estimated runtime

```
runtime ≈ total_calls × (avg_latency_per_call + any_rate_limit_backoff) / concurrency
```
At a conservative ~1–3 s/call sequential, ~2,880 calls ≈ **1–2.5 hours** wall-clock; far less with modest concurrency. The smoke-of-the-pilot (216 calls) is minutes. Runtime is not the binding constraint; **budget is**.

## 6 · Model scope (H2 explicitly out)

The pilot uses **one** deliberately-pinned frontier model (Q-PILOT-2). **H2 (cross-model transfer) is out of scope** and is **not** budgeted here: it requires the two open-weight lineages of Research Decision Q8, which do not yet exist as adapters. No transfer claim is made or funded by this pilot.

## 7 · Recommended stopping rule & maximum budget cap

- **Hard budget cap:** **$[VERIFY — set a deliberate ceiling, e.g. a round figure that comfortably covers §4's computed total with margin]**. The run **must** abort if projected or actual spend reaches the cap.
- **Call cap:** abort if `total_calls` would exceed **[chosen total from §3] × 1.2** (20 % margin for retries).
- **Smoke gate:** run the 216-call smoke-of-the-pilot first; **only proceed to the full run if** parse rate ≥ [VERIFY threshold, e.g. 95 %] and oracle–agent joins are clean.
- **Sanity stop:** abort and inspect if parse-failure rate exceeds [e.g. 10 %] or if any secret/`.env` handling anomaly appears.
- **No auto-retry storms:** cap retries per call (e.g. ≤2) so a transient error cannot loop the budget away.

## 8 · What this budget explicitly does NOT cover

The confirmatory run (Q11/Q12 — far larger N, OSF-registered); the two open-weight model lineages (Q8 / H2); real-dataset curation (Q6); any second pilot iteration after a *refine* verdict.

## 9 · Conservative assumptions used

- Token sizes and prices are **estimates pending `[VERIFY]`**; the linear cost model makes the cap the binding control regardless.
- Sequential calls assumed for runtime (concurrency only reduces it).
- The smoke-of-the-pilot is treated as mandatory, not optional.

## 10 · Lead confirmation

Execution requires this block completed by the lead:

- [ ] `[VERIFY]` token sizes confirmed against one measured real call.
- [ ] `[VERIFY]` per-token prices confirmed against current OpenAI pricing for the pinned model.
- [ ] Full-run `total_calls` and `total_cost` recomputed from the verified inputs: calls = ______, cost ≈ $______.
- [ ] Hard budget cap set: **$______**.
- [ ] Smoke-of-the-pilot (216 calls) to run first; proceed-gate threshold set.
- **Confirmed by / date:** ________________________________

*On confirmation, Q-PILOT-3 is resolved. Execution additionally requires Q-PILOT-1 (advisor ratification) and Q-PILOT-2 (model pin). This document fixes size and budget only; it introduces no research decisions.*
