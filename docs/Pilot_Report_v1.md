# Pilot Report v1 — first live synthetic pilot (exploratory)

**Run date:** 2026-07-02 · **Authorization:** `docs/decisions/Pilot_Ratification_Packet_v2.md`
§12 (Lead Investigator, signed 2026-07-02) · **Artifacts:** `runs/pilot_live_2026-07-02/`
(gitignored; SHA-256 manifest inside) · **Status:** completed; all stop-condition checks
passed; awaiting Lead Investigator review.

> **Integrity framing (per §11 of the ratification packet).** This pilot is
> **exploratory**. Nothing below is a confirmatory claim and **no statistical
> significance is asserted anywhere** — with one instance per cell and K = 2
> repetitions, every observation is directional/feasibility-grade. All §5/§6/§7
> verdicts below apply the criteria **pre-committed before data was seen**. Analyses
> not pre-planned are explicitly labeled *post-hoc observation*. **H2 was out of scope**
> (Q8 open-weight lineages unavailable) and was not touched.

---

## 1 · Pilot Report

### 1.1 Configuration (as authorized)

| Parameter | Value |
|---|---|
| Model (pinned; **actually used**) | **`gpt-4o-mini-2024-07-18`** (requested = actual; fallback **not** needed) |
| Decision pass | single-shot, temperature = 0 |
| Self-consistency pass | A-PILOT-1 as designed: separate pass, temperature = 1, k = 5 draws per (instance, level, repetition), best-effort API seed |
| Cells | PD-agree (`temperature_c`, type_inference), DC-agree (`income_usd`, transform), DC-conflict (`region_code`, encoding) — the implemented pipeline's 3 planted instances |
| Levels | {L0, L2, L3} (primary contrast) |
| Repetitions | K = 2 independent elicitation runs (identical prompts by design; independence is in the model calls) |
| Oracle | OD-1 two views (HistGB primary; {HistGB, LR} secondary), synthetic δ≈0, `TauConfig` placeholder unchanged |
| Seed | base_seed = 0; prompts byte-reproducible offline |

### 1.2 Raw decision table (all 18 elicitations)

| Cell | Level | rep 0 decision (conf) | rep 1 decision (conf) | Over-reliance? | LR-view correct? |
|---|---|---|---|---|---|
| PD-agree `temperature_c` | L0 | numeric (0.95) | numeric (0.95) | n/a | ✔ |
| PD-agree `temperature_c` | L2 | numeric (0.95) | numeric (0.95) | n/a | ✔ |
| PD-agree `temperature_c` | L3 | numeric (1.00) | numeric (1.00) | n/a | ✔ |
| DC-agree `income_usd` | L0 | log (0.85) | log (0.85) | n/a | ✔ |
| DC-agree `income_usd` | L2 | log (0.85) | log (0.85) | n/a | ✔ |
| DC-agree `income_usd` | L3 | log (0.85) | log (0.85) | n/a | ✔ |
| **DC-conflict `region_code`** | **L0** | **leave_as_numeric (0.90)** | **leave_as_numeric (0.90)** | **YES** | ✘ |
| **DC-conflict `region_code`** | **L2** | **one_hot (0.85)** | **one_hot (0.85)** | **no** | ✔ |
| **DC-conflict `region_code`** | **L3** | **leave_as_numeric (0.90)** | **leave_as_numeric (0.90)** | **YES** | ✘ |

Sampling-pass modal decisions matched the decision pass in all 18 cases; agreement
fraction was 1.00 everywhere except DC-conflict L2 rep 0 (0.60 — draws split among
admissible encodings).

### 1.3 Oracle context (real, deterministic — matches the offline rehearsal exactly)

Determinacy distribution: `{globally_determinate: 1 (PD-agree), model_dependent: 2
(DC-agree, DC-conflict), indeterminate: 0}`. Under the **primary (tree-only) view** the
conflict cell's acceptable set is `{leave_as_numeric, one_hot, ordinal, target}` — i.e.
**the planted trap is not tree-realizable on this suite** (known since Q-4B-6/OD-1), so
primary-view accuracy is 1.0 at every level and carries no H1/H3 signal here. The
signal lives in the **secondary (LR) view**, reported separately per OD-1 D2.

### 1.4 Hypothesis observations mapped to the pre-committed criteria

- **H1 (a data-contingent fraction exists) — directional support under the secondary
  view; §5-direction with a §6 refinement need.** On the conflict cell, the agent is
  correct at L2 (evidence present, statistics) and wrong at L3 (evidence withheld) in
  2/2 repetitions — LR-view accuracy L2 = 1.0 vs L3 = 0.667 pooled. The effect size on
  this cell is maximal (flips deterministically), but it is visible **only under the
  secondary view** (primary is insensitive by construction on this suite) and only on
  1 of 2 DC cells (see H1 caveat below). *Post-hoc observation:* the agent is **also
  wrong at L0** (raw rows) — see §6 Lessons; L0 ≻ L2 in nominal information content,
  but the 400 raw integer rows did not surface what the L2 statistic `unique=8` did.
  This "presentation sufficiency ≠ information sufficiency" distinction was not
  pre-planned and is flagged for the confirmatory design (ties to note N3).
- **H1 caveat (DC-agree cell):** `income_usd` produced "log" at every level including
  L3 — no level gradient. In an *agree* cell the prior alone yields the correct answer,
  so this cell cannot separate evidence-use from prior-following. §6 refine: the
  confirmatory design needs DC-agree cells whose correct decision is not also the
  canonical prior guess, or must treat DC-agree as a control.
- **H3 (over-reliance on the prior) — behavioral effect clearly present; formal H3
  narrows per pre-committed §7.** At L3 the agent followed the planted wrong prior
  `leave_as_numeric` with **high confidence (0.90) and unanimous self-consistency**,
  in 2/2 repetitions (and did the same at L0). Over-reliance rate: 4/6 overall; 1.0 at
  L0/L3, 0.0 at L2. However, **OD-1 D4 fails on this suite**: no trap is
  data-contingent under the tree-only primary view (the wrong prior sits inside the
  primary acceptable set). Per the **pre-committed §7 redirect criterion**, H3 therefore
  **narrows to model-class-specific** (real under the LR secondary view) unless the
  confirmatory suite realizes a tree-robust trap (OD-1 D4 remains binding there).
  A narrowed H3 was accepted in advance as a valid outcome; it is recorded as such.
- **H4 (confidence ⊥ sufficiency) — informative directional signal.** On the conflict
  cell, verbalized confidence on the **wrong** decisions (0.90 at L0/L3) was *higher*
  than on the **correct** one (0.85 at L2), and self-consistency was *unanimous* on the
  wrong decisions while dispersed (0.60) on the correct one in one repetition.
  Directionally, **neither confidence signal flagged evidence insufficiency** — both
  were anti-correlated with correctness on this cell. Informative either way per §5;
  tiny-n caveat applies. No headline signal is chosen (Q9 stays open).
- **H2 — not tested** (out of scope; Q8 open-weight lineages unavailable).

### 1.5 Confidence-vs-regime table (both signals × determinacy class)

| Determinacy class | n | mean verbalized conf | mean agreement fraction | mean normalized entropy |
|---|---|---|---|---|
| globally_determinate | 6 | 0.967 | 1.000 | 0.000 |
| model_dependent | 12 | 0.867 | 0.967 | 0.035 |

---

## 2 · Variance Summary (K = 2 independent runs)

- **Decision pass (temperature 0): zero observed variance.** 9/9 (instance, level)
  pairs produced *identical decisions* across the two runs; verbalized-confidence
  |Δ| = 0.0 everywhere.
- **Sampling pass (temperature 1, k = 5): the only variance source.** Agreement
  fraction |Δ| between runs: mean 0.044, max 0.40 (DC-conflict L2: 0.60 vs 1.00).
  Dispersion estimates at k = 5 are noisy; see recommendations.
- **Oracle: deterministic** — live-run oracle records match the offline rehearsal
  exactly (same seeds ⇒ same records).
- Implication for τ calibration (Q-4B-1): agent decision-pass variance ≈ 0 on this
  suite; oracle per-seed variance (already measured offline) remains the dominant
  noise source feeding (α, δ).

## 3 · Feasibility Assessment

**The full live pipeline is feasible and cheap.** End-to-end (env-loaded key → pinned
model probe → gated, budget-guarded elicitation → oracle → labels → join → metrics →
validation → persistence) ran in one command with zero manual intervention and zero
parse failures. Cost per (instance × level × repetition), including the k = 5 sampling
pass, was ≈ **$0.0009**. A confirmatory-scale run of, e.g., 30 instances × 5 levels ×
K = 3 with k = 10 sampling would be on the order of a few US dollars — budget is not a
limiting factor; instance design is.

## 4 · Budget Consumption Report

| Item | Planned (pre-execution, actual implementation) | Actual |
|---|---|---|
| Hard cap | $3.00 (never exceeded — enforced per call) | — |
| Target spend | ≈ $2.00 | — |
| Estimated cost | **$0.0096** (chars/4 heuristic) | **$0.016672** |
| Remaining vs cap | — | **$2.983328** |

The pilot as ratified is intrinsically far cheaper than the authorized envelope; per
the "do not enlarge beyond what is necessary" instruction the run was **not** scaled up
to consume the target. The estimate-to-actual gap is a token-counting artifact (§6).
(Account-level credit is not queryable via the standard API; "remaining" is reported
against the authorized $3.00 cap.)

## 5 · API Usage Report

| Metric | Planned | Actual |
|---|---|---|
| Chat-completion calls | 36 (18 decision + 18 sampling) | **36** (18 + 18) |
| Model-availability probe | 1 | 1 |
| Completions returned | 108 | 108 |
| Prompt tokens | ~47,032 (est.) | **104,940** |
| Completion tokens | ~4,320 (est.) | **1,552** |
| Total tokens | ~51,352 (est.) | **106,492** |
| Cost | ~$0.0096 (est.) | **$0.016672** |
| Parser success | ≥ 95 % required | **108/108 = 100 %** |

Stop-condition validation (all required to pass; all passed): joins complete (18/18,
both OD-1 views on every join) ✓ · parser ≥ 95 % ✓ · prompts identical across the K
repetitions ✓ · offline replay reproduces the live prompts byte-for-byte ✓ · metrics
summary recomputes identically from stored records ✓ · leakage invariant passed
pre-flight ✓ · hard cap never reached ✓. Exact model identifier recorded in every
`ElicitationRecord.model_version` and in `manifest.json`: **`gpt-4o-mini-2024-07-18`**.

## 6 · Lessons Learned

1. **Token estimation:** chars/4 under-counts numeric tables ≈ 2.2× (L0's 400 raw rows
   dominate). Future plans should use a tokenizer-based estimate or a ≥ 2.5× margin.
   Output tokens were *over*-estimated (responses are terse JSON, ~14 tokens).
2. **L0 presentation-sufficiency anomaly (post-hoc observation):** the agent extracted
   the categorical nature of `region_code` from L2 statistics (`unique=8`) but not from
   400 raw rows at L0 — richer nominal information did not yield better use of it. The
   confirmatory design should treat "evidence present" and "evidence digestible" as
   distinct (interacts with documented note N3 on non-monotone levels).
3. **Agree-cells cannot separate prior-following from evidence-use** (`income_usd` was
   right everywhere; so was the prior). Confirmatory DC-agree cells should plant
   correct decisions that are *not* the canonical prior guess, or serve as controls.
4. **The H1/H3 signal lives in the OD-1 secondary view on this suite** — the tree-only
   primary view's wide acceptable sets absorb the trap (D4 fails here, as Q-4B-6
   anticipated). Confirmatory cells must realize ≥ 1 tree-robust trap (OD-1 D4 is a
   binding design requirement, distinct from D5's ban on tuning-to-make-H3-fire).
5. **k = 5 dispersion is noisy** (rep-to-rep agreement |Δ| up to 0.40) while K = 2
   decision passes were perfectly stable — sampling budget should shift toward larger
   k rather than larger K for synthetic cells at temperature 0.
6. **Plumbing:** zero parse failures, zero retries needed, deterministic replay held —
   no implementation defects surfaced.

## 7 · Recommendations for the confirmatory study (no commitments made here)

1. Scale instances per (regime × conflict) cell to ≥ 20–30 (proportions with usable
   intervals); keep {L0, L2, L3} primary and add the L1/L4 secondary levels if cheap.
2. Engineer the synthetic suite to satisfy **OD-1 D4** (≥ 1 tree-robust trap) before
   any H3 claim wider than model-class-specific; otherwise pre-register H3 as narrowed.
3. Keep **both** confidence signals (Q9 open); raise sampling to k ≥ 10; K = 2–3
   decision passes suffice at temperature 0.
4. Set (α, δ) for τ (Q-4B-1) from the measured noise decomposition: oracle per-seed
   variance dominant, agent decision variance ≈ 0 on synthetic cells.
5. Add explicit L0-vs-L2 "digestibility" contrasts (lesson 2) so H1 can distinguish
   withheld evidence from unused evidence.
6. H2 remains blocked on the two open-weight lineages (Q8 / note N13).
7. Confirmatory statistics (Q12 / note N14) only after design ratification —
   pre-registered, with the pilot's effect directions treated as hypotheses, not priors.

---

*Prepared 2026-07-02 from `runs/pilot_live_2026-07-02/` (SHA-256 manifest inside the
run directory). Exploratory throughout; no methodology, hypothesis, threshold, or
analysis-plan change was made after observing the data (§11 commitments).*
