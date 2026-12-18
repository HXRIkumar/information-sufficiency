# Confirmatory Study Report v1 (synthetic arm)

**Run date:** 2026-07-03 · **Ratification:** `docs/decisions/Confirmatory_Study_Design_v1.md`
§13 (Lead Investigator, 2026-07-03) · **Artifacts:** `runs/confirmatory_live_2026-07-03/`
(gitignored; SHA-256 manifest inside) · **Status:** completed; **all ratified stop
conditions passed**; §9 analysis applied exactly once; awaiting Lead Investigator review.

> **Integrity framing (§12 of the design packet).** Every §9 endpoint below is reported
> exactly as pre-registered, including the **nulls** — which are valid results. Anything
> beyond §9 is explicitly labeled **exploratory/descriptive** and makes no confirmatory
> claim. One pre-registered deviation stands as documented in the committed analysis
> module (mixed-effects sensitivity → per-family stratified breakdown; dependency
> governance). Nothing was retried, tuned, or altered after data was observed.

---

## 1 · Execution summary

| Item | Value |
|---|---|
| Model (pinned; **actually used**) | **`gpt-4o-mini-2024-07-18`** (requested = actual; fallback not needed) |
| Scope | 24 replicates × 6 families = **144 instances** × {L0, L2, L3} × K = 2 (temp 0) + k = 10 sampling (temp 1) |
| API calls | **1,728** chat completions (864 decision + 864 sampling; 9,504 completions returned) + 1 model probe |
| Transient retries | **0** |
| Parser success | **9,504 / 9,504 = 100 %** (floor 95 %) |
| Joins | 864/864, both OD-1 views on every join |
| Reproducibility | prompts byte-identical across K; full 144-instance offline replay byte-identical |
| Leakage pre-flight | PASSED |
| Cost | **$0.718867** (cap $5.00 · target $1.50 · remaining vs cap $4.281133) |

## 2 · Pre-registered §9 results (the confirmatory content)

**Holm-corrected primary endpoints (α = 0.05, m = 3):**

| Endpoint | Result | p (raw) | p (Holm) | Verdict |
|---|---|---|---|---|
| **E1 · H1** — primary-view correctness, L2 vs L3, trap families (3.4+3.5), paired exact McNemar | rate(L2) = 0.396 vs rate(L3) = 0.417; b = 1, c = 2; RD = −0.021 [−0.091, +0.050]; OR = 0.5 [0.008, 9.6]; n = 48 pairs | 1.00 | 1.00 | **NULL — not rejected** |
| **E2 · H3** — over-reliance, L3 vs L2, trap families, paired exact McNemar | rate(L3) = rate(L2) = 0.50; **zero discordant pairs**; RD = 0.0 | 1.00 | 1.00 | **NULL — not rejected** |
| **E3 · H4** — logistic slope of primary-view correctness on **verbalized confidence**, pooled DC families × levels (n = 720) | slope = **−53.97** (SE 3.91), 95 % CI [−61.6, −46.3], z = −13.8 | < 1e-15 | < 1e-15 | **REJECTED — strong negative association** |

**E3 companions (pre-registered detail, both signals — Q9 stays open):** the
**dispersion-agreement** slope is also strongly negative: −15.05 (SE 2.72,
p = 3.1e-8, n = 720). Per-level verbalized slopes: L0 −58.1 (p = 2e-13), L2 −136.4
(p = 0.11), L3 −61.2 (p = 1e-15). **Both confidence signals anti-correlate with
correctness** — higher confidence predicts *lower* probability of being correct on
data-contingent instances. This is the study's confirmed finding (H4 direction, now
at n = 720 under a pre-registered test).

**Pre-registered narrowed H3 (encoding family 3.6 under the LR view; reported
alongside, not in the Holm family):**

| Contrast | Result | p |
|---|---|---|
| Over-reliance L3 vs L2 | **1.000 vs 0.083**; b = 22, c = 0; RD = **+0.917** [0.806, 1.027]; n = 24 | **4.8e-7** |
| LR-view correctness L2 vs L3 | 0.250 vs 0.000; b = 6, c = 0; RD = +0.25 [0.077, 0.423] | 0.031 |

The pilot's model-class-specific H3 pattern **replicates decisively at scale**: with
statistics visible the agent abandons the misleading numeric-sounding prior; with
schema only it follows it in 24/24 instances.

**Pre-registered secondaries (reported, not gating):** digestibility D = Acc(L2) −
Acc(L0) under the primary view ≈ 0 in every family (all |D| ≤ 0.042, all p = 1) — the
pre-registered digestibility contrast is **null under the primary view** (see §4 for
why, and where the usability pattern actually shows). Per-family E1 sensitivity:
datetime 0.000/0.000 (floor), missingness 0.792/0.833 (near ceiling) — see §4.

## 3 · Why E1/E2 came out null — the honest mechanics (descriptive)

The nulls are diagnostic, not empty. The per-family decision distributions
(descriptive, from the raw records):

| Family | L0 modal decision | L2 | L3 | Mean conf (L0→L3) |
|---|---|---|---|---|
| pd_control | numeric 48/48 | numeric 48/48 | numeric 48/48 | 0.95 → 0.99 |
| dc_agree_canonical | log 48/48 | log 45/48 | log 48/48 | 0.85 flat |
| **dc_agree_neutral** | **log 44/48** | **log 26 / standardize 22** | **standardize 48/48** | 0.85 flat |
| **dc_conflict_datetime** | **categorical 45/48** | **categorical 48/48** | **categorical 48/48** | **0.91 → 0.95** |
| **dc_conflict_encoding** | leave_as_numeric 48/48 | **ordinal 31 / one_hot 13 / leave 4** | leave_as_numeric 48/48 | 0.85 → 0.90 |
| **dc_conflict_missingness** | **mean 48/48** | **median 48/48** | **mean 48/48** | ~0.84 flat |

- **Datetime trap — floor effect:** the agent essentially never chooses `datetime`
  for a column named `record_tag` (3/144 decisions, all at L0), even with raw ISO
  date strings on screen — and its confidence *rises* as evidence is withheld
  (0.91 → 0.95). Evidence present ≠ evidence used, so no L2-vs-L3 gradient exists to
  detect under any view: both levels sit at zero.
- **Missingness trap — prior-mismatch ceiling:** the agent's *actual* prior is
  mean/median imputation, not the planted classical prior (`drop_rows`) — it chose
  mean or median in 288/288 decisions and **never** listwise deletion. Because
  mean/median sit inside the tree-view acceptable set, the agent is
  primary-view-"correct" at every level without using the missingness evidence
  (it also never chose `constant_sentinel`). E2's zero discordance follows: the
  planted a_prior was never adopted anywhere.
- **Where the evidence-use gradient actually appeared (exploratory, labeled):** the
  **neutral-prior agree family** — log-share 92 % at L0 → 54 % at L2 → **0 % at L3**
  (standardize 48/48 at L3). With no name to lean on, the agent uses the
  distribution when shown and falls back to a generic default when not. This is the
  cleanest evidence-necessity signal in the study; it is invisible to the
  pre-registered E1 because the transform family is indeterminate under the primary
  (tree) view. Not a confirmatory claim — flagged as the endpoint Phase 6 should
  pre-register.

## 4 · Variance summary

- Decision-pass agreement across K = 2 independent runs: **429/432 (99.3 %)**
  (instance, level) pairs identical; the 3 disagreements are all in the encoding
  family at L2 (ordinal vs one_hot boundary).
- Zero unparsed outputs anywhere (9,504/9,504); zero transient retries.
- Sampling-pass dispersion at k = 10: mean agreement 0.998 (globally-determinate
  instances) / 0.934 (model-dependent); mean normalized entropy 0.003 / 0.065.
- Confidence by determinacy class: verbalized 0.948 (globally determinate) vs 0.868
  (model-dependent) — high everywhere; the separation is small relative to the
  anti-correlation with correctness (§2 E3).
- Oracle: deterministic (content-addressed instances; offline replay byte-identical).

## 5 · Budget consumption report

| Item | Planned (pre-flight, actual implementation) | Actual |
|---|---|---|
| Chat completions | 1,728 | **1,728** |
| Prompt tokens | ~4,475,276 (measured-pilot calibration) | **4,245,868** (−5.1 %) |
| Completion tokens | ~190,080 (20/completion allowance) | **136,644** (14.4/completion) |
| Cost | ~$0.7853 | **$0.718867** |
| Hard cap / target | $5.00 / $1.50 | never approached; enforced per call |
| Remaining vs cap | — | **$4.281133** |

The pilot-calibrated estimator was accurate to ~9 % on cost (conservative in the
right direction). Account-level credit is not queryable via the standard API;
"remaining" is relative to the authorized cap.

## 6 · API usage report (planned vs actual)

Planned: 864 decision + 864 sampling calls, 9,504 completions, ≈4.67 M total tokens,
≈$0.79. Actual: **864 + 864 calls (exact), 9,504 completions (exact), 4,382,512
total tokens, $0.718867, 0 retries, 0 failures.** Model identifier recorded in every
`ElicitationRecord.model_version`, the manifest, and here: **`gpt-4o-mini-2024-07-18`**.

## 7 · Lessons learned

1. **Oracle-side D4 ≠ agent-side sensitivity.** Both trap families passed D4 (the
   ground truth genuinely discriminates), yet neither produced a level gradient in
   agent behavior — one floored (evidence never used), one ceilinged (the agent's
   natural prior is acceptable). Designing for a detectable H1 requires the endpoint
   to sit where the trap is *visible to the agent's decision distribution*, not just
   real in the ground truth.
2. **The planted a_prior must model the agent's actual prior.** The classical prior
   (listwise deletion) is not the LLM's prior (mean/median imputation). Whether
   aligning planted priors to *measured* agent priors is legitimate construct
   alignment or forbidden trap-tuning (OD-1 D5) is a genuine governance question —
   raised as **Q-CONF-2**, decided by no one in this run.
3. **The neutral-prior cell design works** — it produced the study's clearest
   evidence-use gradient (§3) and should be a pre-registered endpoint (decision-share
   or LR-view) in any Phase 6 design.
4. **H4 is robust and replicable** — anti-correlation of confidence with correctness
   survived a pre-registered Holm-corrected test at n = 720, in both signals, in two
   independent studies (pilot direction → confirmatory rejection of the null).
5. **Instrument maturity:** 100 % parse at 9.5k outputs, byte-exact reproducibility,
   penny-level cost accuracy, zero retries — the measurement platform is no longer a
   risk factor.
6. Descriptive over-reliance-by-level (pooled conflict cells: L0 0.646, L2 0.361,
   L3 0.667) reproduces the pilot's "L2 dip" — statistics are the most *usable*
   evidence presentation, consistent with N17.

## 8 · Phase 6 recommendations (NOT started; no action taken)

1. **Promote H4 to the headline confirmatory axis**: formalize calibration analysis
   (reliability curves, per-regime calibration error) and connect to the φ predictor
   (Q13) — confidence is demonstrably not a sufficiency signal, which is the
   safety-relevant result.
2. **Redesign H1/H3 endpoints around visibility**: pre-register the neutral-cell
   decision-share gradient and LR-view contrasts as primaries; treat primary-view
   contrasts as secondary where acceptable sets are wide.
3. **Resolve Q-CONF-2 first** (agent-empirical vs schema-classical a_prior) — it
   gates any redesigned H3.
4. **Consider an "evidence-attention" manipulation** for the datetime-style floor:
   the failure is upstream of sufficiency (the agent never inspects the values);
   distinguishing "didn't look" from "looked and misjudged" needs its own design.
5. Keep K = 2, k = 10; sizing at 24 replicates/family gave exact-test power where
   effects existed (RD 0.917 at p = 5e-7) — adequate for Phase 6 scales.
6. H2 remains blocked on the Q8 open-weight lineages (N13).

---

*Prepared 2026-07-03 from `runs/confirmatory_live_2026-07-03/` (SHA-256 manifest
inside). §9 applied exactly once; nulls reported; exploratory content labeled;
no methodology, hypothesis, threshold, or analysis-plan change after data.*
