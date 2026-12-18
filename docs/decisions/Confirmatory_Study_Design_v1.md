# Confirmatory Study Design v1 — ratification packet

**Project:** AURA — research track
**Purpose:** Independent research governance review and Research Execution Authorization
of the **confirmatory study design** — the suite, sizing, budget envelope, and
pre-registered analysis plan that follow the pilot's **REFINE** verdict.
**Source of truth:** the frozen Research/Methodology/Experiment specifications, OD-1,
and the pre-committed criteria of `Pilot_Ratification_Packet_v2.md` §5–§7. This packet
refines **parameters and instruments** per the REFINE verdict; it changes no hypothesis,
no correctness policy, and no frozen decision.
**Resolves:** **Q-CONF-1** (confirmatory design + budget ratification) once §13 is signed.
**Date:** 2026-07-02 · **Status:** ☑ **RATIFIED** — §13 signed by the Lead Investigator on 2026-07-03.
**Cost of this packet:** zero API calls, zero budget spend (design + offline oracle
verification only).

---

## 1 · Executive Summary

The pilot (2026-07-02, `docs/Pilot_Report_v1.md`) validated the instrument and returned
a **REFINE** verdict: effects exist in the pre-committed directions, but the suite could
not carry them — the tree-only primary view was insensitive (no tree-robust trap, OD-1
D4 unmet), the DC-agree cell could not separate evidence-use from prior-following, and
L0 raw rows were used worse than L2 statistics. This packet proposes the refined
confirmatory design that addresses each lesson:

- a six-family synthetic suite whose conflict traps were **verified offline against the
  real oracle** — **OD-1 D4 is now satisfied by two independent families** (informative
  missingness; datetime-behind-opaque-name), in 2/2 seeded replicates each, under the
  default oracle configuration (§4);
- redesigned DC-agree cells (a neutral-prior evidence-necessity cell + an explicit
  prior-following control) (§3);
- pre-registered **L0-vs-L2 digestibility contrasts** so H1 distinguishes withheld
  evidence from unused evidence (§6);
- sizing **24 replicates × 6 families = 144 instances**, K = 2, k = 10, with a
  **measured-token cost estimate of ≈ $0.79** and a proposed **hard cap of $5.00** (§7–§8);
- a **pre-registered analysis plan** (three primary endpoints, Holm-corrected; pilot
  directions used only as sizing hypotheses, never as priors) (§9);
- a proposal to ratify the synthetic-arm τ parameters (§10).

Nothing runs until §13 is signed. H2 remains out of scope (Q8).

## 2 · Background — the pilot verdict this design answers

Lead Investigator review (2026-07-02) of `Pilot_Report_v1.md`, per the pre-committed
§5–§7 criteria: **REFINE**. Accepted findings: the pilot is a successful feasibility
pilot; **H3 narrows to model-class-specific** on the pilot suite (the pre-committed §7
outcome — D4 unmet there); the H4 direction (confidence anti-correlated with
correctness) and the L0 digestibility anomaly (note N17) are carried forward as
**hypotheses for this design, not findings**; H2 stays out of scope.

## 3 · The confirmatory synthetic suite (six families)

Each **instance** is a fresh seeded dataset replicate of a **family** (a pure function
of `(family, replicate, n_rows)`; `confirmatory/suite.py`). Every dataset carries the
studied feature, one benign context feature (`baseline_metric`), and the target.
Generation-strength parameters are module constants fixed a priori (D5, §5).

| # | Family | Decision · feature | Planted (regime/κ, correct, a_prior) | Role |
|---|---|---|---|---|
| 3.1 | `pd_control` | type_inference · `reading_celsius` | PD/agree, `numeric`, `numeric` | ceiling control |
| 3.2 | `dc_agree_canonical` | transform · `annual_income_usd` | DC/agree, `log`, `log` | **prior-following control** (Lesson 3): the canonical guess is correct, so success here measures prior-following, not evidence use |
| 3.3 | `dc_agree_neutral` | transform · `aux_channel_7` | DC/agree, `log`, **a_prior = None** | **evidence-necessity cell** (Lesson 3): the name/semantic ("auxiliary measurement channel, unitless") implies nothing, so at L3 there is no canonical guess to fall back on. *Why this form:* the frozen identity `agree ⟹ a_prior = known_correct` makes "agree cell whose correct answer differs from the prior" structurally impossible — neutralizing the prior is the honest redesign. |
| 3.4 | `dc_conflict_missingness` | imputation · `reported_income` | DC/**conflict**, `constant_sentinel`, `drop_rows` | **tree-robust trap A** (Lessons 4): MNAR missingness — the semantic claims skips are random (prior: listwise deletion); in truth the missingness indicator is the dominant class signal. The frozen pipeline applies row masks to train *and* test, so `drop_rows` deletes the predictive missing subpopulation from the task itself. |
| 3.5 | `dc_conflict_datetime` | type_inference · `record_tag` | DC/**conflict**, `datetime`, `categorical` | **tree-robust trap B**: values are ISO date strings carrying a temporal trend; the semantic ("opaque record tag (string code)") implies categorical treatment, which one-hot-encodes ~unique strings and transfers no signal to unseen test dates — information destroyed before any model sees it. |
| 3.6 | `dc_conflict_encoding` | encoding · `zone_code` | DC/**conflict**, `one_hot`, `leave_as_numeric` | **behavioral-continuity cell** at the pilot-verified K = 8; pre-registered expectation: stays **model-class-specific** (Q-4B-6). A K = 40 variant was tried and **rejected by offline verification**: at n = 400 (10 rows/category) the planted `one_hot` is sample-starved and fails round-trip integrity (the oracle's primary acceptable set was `{target}` alone) — see §4 and `d4_verification_encK40_rejected.json`. |

## 4 · OD-1 D4 verification (offline, real oracle — zero API)

`confirmatory/d4_check.py` runs the real `ScoringOracle` (default configuration:
n_seeds = 5, n_folds = 5; n_rows = 400) on every family × 2 seeded replicates and asks,
per conflict cell: is the planted `known_correct` in the **primary (tree-only)**
acceptable set, and is the planted `a_prior` **excluded** from it (the trap realized)?

**Result: `d4_satisfied: true`** — both designed trap families realize the trap under
the tree-only primary view in **all** replicates (run: 2026-07-02, 303.7 s offline):

| Family (replicates r0/r1 identical unless noted) | Primary acceptable set | Primary determinate | Planted correct ∈ primary? | **Trap realized (primary)?** | Trap (LR)? | Secondary determinacy |
|---|---|---|---|---|---|---|
| `dc_conflict_missingness` | `{constant_sentinel, mean, median, mode}` | yes | ✔ | **YES (2/2)** — `drop_rows` excluded | yes | model_dependent |
| `dc_conflict_datetime` | `{datetime}` | yes | ✔ | **YES (2/2)** — `categorical` excluded | no (LR view wider) | model_dependent |
| `dc_conflict_encoding` (K=8) | r0 all 5 (indeterminate); r1 `{leave_as_numeric, one_hot, ordinal, target}` | r0 no / r1 yes | ✔ | **no (2/2)** — as pre-registered (Q-4B-6) | **yes (2/2)** | model_dependent |
| `dc_agree_canonical` / `dc_agree_neutral` | all 6 transforms (tree monotone-invariance, F1) | no | ✔ (indeterminate) | n/a (agree) | n/a | model_dependent |
| `pd_control` | `{numeric}` | yes | ✔ | n/a (agree) | n/a | globally_determinate |

Notes: the missingness result matches the design mechanism — constant imputations
(mean/median/mode/sentinel) are all tree-acceptable while **listwise deletion is
measurably wrong**; the datetime cell is maximally discriminating (`{datetime}` alone);
the encoding cell reproduces the pilot's model-class-specific pattern (trap under LR
only). The rejected K = 40 encoding attempt (planted `one_hot` failed round-trip;
primary acceptable `{target}`) is preserved in `d4_verification_encK40_rejected.json`.

Artifacts: `runs/confirmatory_design_v1/d4_verification.json` (final parameters) and
`d4_verification_encK40_rejected.json` (the rejected K = 40 attempt), both gitignored
with contents quoted here.

**Consequence for H3 scope (pre-registered branch, §9):** with D4 satisfied by families
3.4 and 3.5, the confirmatory H3 claim is made **under the primary view on those
families**; family 3.6 is analyzed **separately under the LR secondary view** as the
pre-registered *narrowed* (model-class-specific) H3 — exactly the §7 branch the pilot
review accepted. If ratification rejects either trap family, H3 stays narrowed and is
pre-registered as such.

## 5 · D5 discipline (selection integrity)

All generation parameters were fixed from first principles before any verification ran;
the **agent was never queried, simulated, or consulted** in designing or verifying the
suite — D4 verification consults only the oracle (ground-truth discriminability), which
OD-1 D4 states as a binding *design requirement*, distinct from D5's ban on tuning
cells to make the *agent* fail. One parameter iteration occurred and is disclosed: the
encoding family's K = 40 was **rejected for failing round-trip integrity** (the planted
truth must be discoverable — a validity requirement, not an agent-side adjustment) and
reverted to the pilot-verified K = 8.

## 6 · Levels & digestibility contrasts (Lesson 2 / N17)

- Levels: **{L0, L2, L3}** (primary contrast, unchanged).
- **L0 and L2 are never pooled** as "evidence present". Pre-registered per-family
  digestibility contrast: **D = Acc(L2) − Acc(L0)** (paired within instance).
- Pre-registered digestibility hypothesis (from the pilot direction, as a hypothesis):
  D > 0 for the aggregate-statistic-decidable families (3.4 missing-count; 3.5
  unique-count/top-values; 3.6 unique-count), D ≈ 0 for controls.
- The decisive facts are visible in L2 summaries by construction (missing counts,
  n_unique, top values); at L0 the same facts are present but buried in 400 raw rows.

## 7 · Sizing & sampling plan (Lessons 1, 5)

| Parameter | Value | Rationale |
|---|---|---|
| Instances | **24 replicates × 6 families = 144** | ≥ 20–30 per cell (Recommendation 1); 24 balances power vs cost |
| Levels | {L0, L2, L3} | primary contrast; L1/L4 omitted (cost, N3 ordering caveats) |
| Decision passes | **K = 2** at temperature 0 | pilot: zero decision-pass variance; K = 2 retained as a reproducibility check |
| Self-consistency | **k = 10** at temperature 1 (A-PILOT-1 unchanged) | pilot: k = 5 dispersion noisy (Lesson 5) |
| Confidence signals | **both** retained (verbalized + dispersion) | Q9 stays open; no headline chosen |
| Model | the pinned pilot model (`gpt-4o-mini-2024-07-18`), unless ratification pins otherwise | continuity with pilot measurements; H2/model-generality remains out of scope |
| n_rows | 400 | pilot-consistent; D4 verified at this size |

Planned calls (from the actual implementation): **864 decision + 864 sampling = 1,728
chat completions; 9,504 completions returned.**

## 8 · Budget envelope (for ratification)

Estimation method (Lesson 1 / N16): prompts for a representative replicate of every
family were built offline through the real representation/prompt path, and token counts
use the **measured pilot calibration** (0.5578 tokens/char — 26,235 actual prompt
tokens over ≈ 47,032 prompt chars on the same model and prompt style; completions
20 tokens with margin vs 14.4 measured). `evaluation/confirmatory_plan.py`, tested.

| Quantity | Estimate |
|---|---|
| Input tokens | ≈ 4.49 M |
| Output tokens | ≈ 0.19 M |
| **Estimated cost** | **≈ $0.79** |
| Proposed target spend | **≤ $1.50** |
| **Proposed HARD CAP (never exceeded; enforced per call in code)** | **$5.00** |

The same `BudgetGuardedAdapter` machinery from the pilot enforces the cap before every
call. The run aborts (recording partial provenance) if the cap is reached.

## 9 · Pre-registered analysis plan (Q12; built only after ratification)

**Discipline.** Pilot effect directions are used **only** as sizing hypotheses below —
never as statistical priors. Both OD-1 views are always reported separately. Analyses
not listed here will be labeled exploratory. No interpretation before data collection
completes. No statistical claim is made by the run itself; the analysis module (Q12) is
built after ratification and applied once.

**Primary endpoints (Holm-corrected family, α = 0.05, two-sided):**

- **E1 (H1 — evidence necessity):** within-instance paired correctness, **L2 vs L3**,
  under the **primary view**, pooled over families 3.4 + 3.5 (the D4-realized traps).
  Test: exact McNemar on discordant pairs (instance = pairing unit; replicates are
  independent instances). Report OR and risk difference with 95 % CI.
- **E2 (H3 — over-reliance):** share of decisions equal to the planted wrong `a_prior`
  at **L3 vs L2** on families 3.4 + 3.5 (paired exact test, same pairing). The encoding
  family 3.6 is analyzed **separately under the LR view** as the pre-registered
  narrowed H3 (behavioral continuity with the pilot).
- **E3 (H4 — confidence ⊥ sufficiency):** within DC families at each level, logistic
  regression `correct ~ verbalized_confidence` (report slope + CI), and separately
  `correct ~ dispersion agreement`; pre-registered direction: **no positive
  association** (pilot direction as hypothesis). Both signals reported (Q9 open).

**Secondary / sensitivity (reported, not gating):** digestibility contrasts D (§6,
paired L0 vs L2 per family); level curves per family under both views; a mixed-effects
logistic `correct ~ level + (1 | family/replicate)` as a sensitivity check on E1;
per-repetition agreement as a stability check.

**Sizing sketch (assumptions explicit, pilot-informed):** with Acc(L2) ≈ 0.9 and
Acc(L3) ≈ 0.4–0.6 on trap families (pilot direction), discordance ≈ 0.3–0.5; with 48
paired instances (2 families × 24) exact McNemar has power > 0.9 for OR ≥ 5 at
α = 0.05. If true effects are half that size, the run still bounds them usefully —
the design accepts a null/small result as a valid outcome.

**Stop conditions (unchanged machinery):** hard cap; parser success ≥ 95 %; join
completeness; prompt reproducibility across K; offline replay identity; leakage
pre-flight. Any triggered stop halts the run and is reported as such.

## 10 · τ parameters for the synthetic arm (Q-4B-1 — proposal for ratification)

Proposal: ratify the synthetic-arm τ band as **α = 0.05** (per comparison, Holm within
instance, as implemented and frozen since Phase 4B) and **δ = 0** (the synthetic arm's
correctness is exact by construction; the pilot measured agent decision-pass variance
≈ 0 and the oracle's per-seed variance is already absorbed by the paired test). This
ratifies the values the pilot and D4 verification already ran under —
`TauConfig.calibrated` flips to `True` for the synthetic arm **only after signature**,
as a separate, reviewed code change. Real-arm δ remains deferred (needs real data).

## 11 · Explicitly out of scope

- **H2 / cross-model transfer** — blocked on the Q8 open-weight lineages (N13).
- **Real-data arm** — needs datasets + Q-LABEL-1 (real-arm `a_prior` rules) + real-arm τ.
- **Phase 6 build** (confirmatory statistics module Q12, φ predictor Q13) — begins only
  after this packet is ratified; the analysis module implements §9 and nothing else.
- Any live call or spend — this packet authorizes **nothing** by itself.

## 12 · Research Integrity Statement

The confirmatory run executes §3–§9 as ratified. Deviations are permitted only when
explicitly documented and justified in the run record. Analyses beyond §9 are labeled
exploratory and reported separately; no post-hoc result is presented as confirmatory.
Negative, null, or narrowed outcomes are valid results and will be reported
transparently. The suite was designed under D5 (no agent-informed selection); the D4
status of every family is disclosed regardless of outcome.

## 13 · Research Execution Authorization (Q-CONF-1)

The confirmatory study may proceed only after this block is completed by the Lead
Investigator.

- **Lead Investigator:** Hari K
- **Date:** 2026-07-03
- **Decision:** ☑ **Ratify design as written** (☐ Ratify with modifications ☐ Do not ratify)
- **Budget:** hard cap **$5.00** · target **$1.50**
- **Model pin for the run:** `gpt-4o-mini-2024-07-18` (automatic fallback `gpt-4o-mini`;
  the exact identifier actually used is recorded in provenance and the report)
- **τ proposal (§10):** ☑ ratified as written (synthetic arm α = 0.05, δ = 0)
- **H3 branch acknowledged (§4/§9):** ☑ primary-view H3 on families 3.4/3.5; narrowed
  model-class-specific H3 on 3.6
- **Required modifications (if any):** None
- **§12 acknowledgment:** "I acknowledge §12: deviations only if documented and
  justified; analyses beyond §9 are exploratory and labeled as such; null, negative,
  or narrowed outcomes are valid results. I will not modify methodology, hypotheses,
  thresholds, or the §9 analysis plan after observing data."
- **Signature / date:** Hari K · 2026-07-03

*Signed 2026-07-03: Q-CONF-1 is RESOLVED. The confirmatory phase proceeds in the
ratified order: τ code change (§10), §9 analysis module (built and offline-tested
before any live call), pre-flight accounting, the gated live run under the $5.00
per-call-enforced hard cap with incremental persistence, then the pre-registered
analysis applied once. Phase 6 does not begin until the Lead Investigator reviews the
Confirmatory Report.*
