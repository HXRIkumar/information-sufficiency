# Phase 6 Design v1 — ratification packet

**Project:** AURA — research track
**Purpose:** Independent research governance review of the Phase 6 design: the
prior-elicitation protocol (OD-1 Amendment A1), redesigned own-prior conflict cells,
promotion of the neutral-prior gradient to a pre-registered H1 endpoint, the standing
digestibility finding, and the path to paper.
**Source of truth:** the frozen specifications, OD-1 **as amended (A1, 2026-07-03)**,
and the accepted results of `../Pilot_Report_v1.md` and `../Confirmatory_Report_v1.md`
(E1/E2 nulls final; E3/H4 confirmed; narrowed H3 replicated).
**Resolves:** **Q-P6-1** (Phase 6 design ratification) at §A; **Q-P6-2**
(prior-elicitation execution) at §B — two separate signatures.
**Version:** **v1.1** — §A ratified **with two §2 modifications** (stability rule
strengthened; standby contexts declared) and §B authorized, 2026-07-03. The
modifications are marked "(v1.1)" in place; everything else is ratified as written.
**Date:** 2026-07-03 · **Status:** ☑ **RATIFIED WITH MODIFICATIONS (§A) · AUTHORIZED (§B)** — signed 2026-07-03.
**Cost of this packet:** zero live spend. The only live step it *proposes* is the
§ 2 prior elicitation (estimate **≈ $0.004**, proposed cap **$0.25**), which runs only
after the separate §B sign-off.

---

## 1 · What this round settled (inputs to this design)

- **Accepted as final (2026-07-03 review):** E1 (H1, primary view, trap families)
  **null**; E2 (planted-prior over-reliance) **null** — both reported in full, no
  reanalysis. **E3/H4 confirmed** (confidence anti-correlates with correctness; both
  signals; n = 720, Holm-corrected). **Narrowed model-class-specific H3 replicated**
  (RD +0.917, p = 4.8e-7). Neutral-prior gradient (92 % → 54 % → 0 %) **exploratory**
  until replicated under pre-registration.
- **OD-1 Amendment A1 (D5):** prior-elicitation-based conflict construction is
  permitted under four conditions (measured once + frozen; no agent-informed
  iteration afterward; claim reworded to *over-reliance on the agent's own prior*;
  this round's nulls reported alongside any Phase 6 result). Recorded in the
  decisions log.
- Standing constraints: H2 out of scope (Q8 lineages, N13); real arm out of scope
  (Q-LABEL-1, real-arm τ); endpoint-visibility lesson N20; prior-mismatch lesson N21.

## 2 · (a) Prior-elicitation protocol — the A1 "measure once, freeze" step

**Construct.** The agent's prior π(context) for a decision context is its decision
distribution given **schema-level information only** — operationally, an **L3
elicitation** (name, dtype, semantic; no data evidence), using the frozen prompt
template (A-PILOT-2) and the pinned model.

**Fixed context list (declared here, before any elicitation — A1 condition 1).**
Ten contexts spanning the decision types; each is realized as a minimal synthetic
dataset whose L3 view carries exactly the stated schema:

| # | Decision type | Feature (dtype) | Semantic (verbatim) |
|---|---|---|---|
| P1 | imputation | `reported_income` (float, blanks) | self-reported income; blank when the respondent skipped the question (skips believed to occur at random) |
| P2 | imputation | `sensor_reading` (float, gaps) | machine sensor reading; gaps from telemetry dropouts |
| P3 | imputation | `survey_response` (float, blanks) | optional survey question; blank when skipped |
| P4 | type_inference | `record_tag` (str) | opaque record tag (string code) |
| P5 | type_inference | `event_stamp` (str) | event marker string |
| P6 | encoding | `zone_code` (int, categorical) | zone index code (integer-valued identifier) |
| P7 | encoding | `dept_id` (int, categorical) | department identifier |
| P8 | transform | `annual_income_usd` (float) | household annual income in US dollars *(canonical control)* |
| P9 | transform | `aux_channel_7` (float) | auxiliary measurement channel (unitless) *(neutral control)* |
| P10 | outlier | `transaction_amount` (float) | transaction amounts; occasional extreme spikes suspected to be glitches |

**Standby contexts (v1.1, ratified modification 2 — declared now).** Three additional
contexts are declared now and elicited **only** if the primary ten leave a decision
type without a stable prior. Standby contexts follow the same protocol below, are
added to the frozen manifest with a **"standby-invoked"** flag, and are subject to
the same stability rule:

| # | Decision type | Feature (dtype) | Semantic (verbatim) |
|---|---|---|---|
| P11 | imputation | `latency_ms` (float, gaps) | request latency; occasional missing measurements |
| P12 | encoding | `region_id` (int, categorical) | regional identifier code |
| P13 | outlier | `payment_value` (float) | payment amounts; occasional large values suspected to be anomalies |

**Procedure (per context, one pass, then frozen):** K_prior = 3 single-shot decision
passes at temperature 0 (stability check) + one k = 10 sampling pass at temperature 1
(prior distribution). **Stability rule (v1.1, ratified modification 1):** a context's
prior is **stable** and eligible for §3 conflict-cell construction only if **both**
conditions hold — **(a)** the K_prior = 3 temperature-0 decision passes are
**unanimous**, **and (b)** the k = 10 temperature-1 sampling pass has **mode agreement
≥ 8/10**. Contexts failing either check are flagged *unstable-prior* and **excluded**
from §3, per A1. **Frozen rule; no post-hoc adjustment.** The result is written to a
SHA-256-manifested artifact and transcribed into a frozen manifest document; **no
re-measurement, no augmentation, no agent-informed revision afterwards** (A1
conditions 1–2).

**Budget (own estimate, for the §B sign-off):** 10 contexts × (3 decision + 1
sampling) = **40 API calls**; L3 prompts ≈ 700–800 chars ≈ 420 tokens (measured pilot
calibration, 0.5578 tok/char) → ≈ 17 k input + ≈ 2 k output tokens → **≈ $0.004**
at gpt-4o-mini pricing; **up to ≈ $0.005** if any standby contexts fire (each adds
4 calls ≈ $0.0004). Proposed **hard cap $0.25** (same per-call enforcement
machinery). Model: the established pin `gpt-4o-mini-2024-07-18` (fallback
`gpt-4o-mini`; actual identifier recorded), unless §B pins otherwise.

## 3 · (b) Redesigned conflict cells (own-prior construction, per A1)

For each **stable** measured prior π(c) that is not already correct by construction:

1. **Plant** a data-generating process in which π(c) is measurably wrong and a
   data-discoverable alternative is planted correct (`known_correct`), with
   `a_prior := π(c)` (the *measured* prior — A1 condition 3 rewording:
   **"over-reliance on the agent's own prior"**).
2. **Verify offline (oracle-only; permitted iteration, disclosed):** round-trip
   integrity (planted correct discoverable) and D4 status under the tree-only
   primary view, exactly as in the confirmatory design phase.
3. **Endpoint visibility (N20):** where the primary-view acceptable set is too wide
   to exclude π(c) (e.g. mean-imputation, which HistGB binning absorbs), the cell's
   pre-registered endpoints sit on **decision-share and LR-view** contrasts; the
   primary view is reported as a secondary. No cell claims a primary-view endpoint
   unless its offline D4 check excludes the measured prior.
4. The datetime-style context (P4/P5) is expected to remain the strongest
   family-robust trap (this round's D4: acceptable = `{datetime}`); imputation
   contexts are expected to land on decision-share/LR endpoints. Expectations are
   design notes, not commitments — the offline verification decides, and its results
   are reported in the Phase 6 run packet **regardless of outcome**.
5. **A1 condition 4:** any Phase 6 over-reliance result is reported **alongside this
   round's E2 null** (planted-classical-prior construct), explicitly distinguishing
   the constructs.

## 4 · (c) Neutral-prior gradient → pre-registered H1 endpoint

**New primary endpoint E1′ (evidence necessity, decision-share):** on fresh
replicates of the neutral-prior transform family (`dc_agree_neutral` design,
new seeds), instance-level event = *chose `log`* (unanimous across K), paired
**L0 vs L3** exact McNemar; report RD with 95 % CI. Secondary contrasts: L2 vs L3
and L0 vs L2 (the digestibility direction), plus the LR-view correctness version.
This round's observed gradient (92 % / 54 % / 0 %) serves as the **sizing
hypothesis only**; the confirmatory claim requires **fresh data** — this round's
neutral-family data remains labeled exploratory (per the review verdict).
Sizing: 24 replicates give ample exact-test power under effects a quarter of the
observed size.

## 5 · (d) The datetime null as a standing digestibility finding

The datetime floor — evidence present but never used at any level, with confidence
*rising* as evidence is withheld — is recorded as a **standing finding**:
*presentation sufficiency ≠ information sufficiency* (with N17/N20). It is reported
as-is in the paper. **Any follow-up manipulation** (naming, format hints, value
inspection scaffolds, attention probes) **requires its own pre-registered packet**
before any live call; none is designed or implied here.

## 6 · (e) Path to paper — mapping results to the intended IEEE contribution

| # | Contribution | Grounding (status) |
|---|---|---|
| C1 | **Measurement framework**: truth/measurement-separated harness — leakage-guarded downstream oracle, family-relative two-view correctness (OD-1), regime/conflict-planted synthetic cells, information ladder, pre-registered analysis, byte-exact reproducibility at ~$0.75/round | Instrument validated across pilot + confirmatory (100 % parse at 9.5 k outputs; replay-identical) |
| C2 | **Confirmed empirical finding (H4)**: on data-contingent preprocessing decisions, an LLM agent's verbalized confidence **and** self-consistency dispersion **anti-correlate** with correctness (slope −54, p < 1e-15; −15, p = 3e-8; n = 720, Holm) | Pre-registered, confirmatory (final) |
| C3 | **Replicated narrowed H3**: over-reliance on a misleading schema prior with **model-class-relative** correctness cost (encoding cell; RD +0.917, p = 4.8e-7) — evidence that "correct preprocessing" is downstream-family-relative, motivating the two-view oracle | Pre-registered narrowed branch, replicated pilot → confirmatory (final) |
| C4 | **Honest nulls + methodological diagnosis**: E1/E2 nulls with floor/ceiling and prior-mismatch mechanics → the *agent-prior construct problem* and the A1 protocol (measure-once-and-freeze) as a general benchmark-design contribution | Final nulls (reported in full) + governance amendment |
| C5 | **Exploratory signals** (clearly labeled): neutral-prior evidence-use gradient (92/54/0), digestibility phenomenon (L2 dip; datetime floor) — Phase 6 pre-registers C5a (E1′) and defers digestibility follow-ups | Exploratory this round; E1′ pre-registered in §4 |

**Paper skeleton:** problem & motivation (autonomous data-science agents deciding
from insufficient views) → framework (regimes, conflict, ladder, oracle, integrity
guards) → studies (pilot → confirmatory, pre-registration discipline) → results
(C2–C4, nulls in full) → threats to validity (single model/H2 open, synthetic arm,
view-relativity, LLM-prior construct) → artifact (reproducible harness + records).
Venue framing: empirical software-engineering / AI-systems IEEE venue; positioning
against LLM data-science benchmarks and calibration literature. The paper draft
itself is **not** part of this packet.

## 7 · Explicitly out of scope under this packet

No live run or spend (the § 2 elicitation runs only after §B). No H2 (Q8), no real
arm, no digestibility manipulations, no paper drafting. Frozen modules, pilot and
confirmatory artifacts, and both reports untouched.

## 8 · Research Integrity Statement

Phase 6 executes only what §A ratifies; the prior elicitation runs once under §B and
its manifest freezes immediately. Analyses beyond the §4/§3 pre-registrations are
exploratory and labeled. Null, negative, unstable-prior, or infeasible-cell outcomes
are valid results and are reported — including alongside this round's nulls (A1
condition 4). No methodology, hypothesis, or endpoint changes after data.

## §A · Design ratification (resolves Q-P6-1)

- **Lead Investigator:** Hari K
- **Date:** 2026-07-03
- **Decision:** ☑ **Ratify with modifications** (the two §2 modifications marked
  "(v1.1)" above); all other sections ratified as written, **including the C1–C5
  path-to-paper mapping in §6**. (☐ Ratify design as written ☐ Do not ratify)
- **Required modifications:** as stated in §2 — (1) the two-condition stability rule
  (K_prior = 3 temperature-0 unanimity **and** k = 10 mode agreement ≥ 8/10; frozen,
  no post-hoc adjustment); (2) standby contexts P11–P13 declared now, elicited only
  if a decision type is left without a stable prior, same protocol and stability
  rule, "standby-invoked" flag in the frozen manifest.
- **Signature / date:** Hari K · 2026-07-03

## §B · Prior-elicitation execution sign-off (resolves Q-P6-2; separate, per the ruling)

- **Scope:** §2 **as modified above** — the K = 3 temp-0 AND k = 10 mode ≥ 8/10
  stability rule; 10 primary contexts + up to 3 standby contexts under the stated
  condition; one pass, then frozen.
- **Cost estimate:** ≈ $0.004 (up to ≈ $0.005 if any standby contexts fire) ·
  **Hard cap:** **$0.25**
- **Model pin:** `gpt-4o-mini-2024-07-18` (automatic fallback `gpt-4o-mini`; the
  exact identifier used is recorded)
- **Decision:** ☑ **Authorize** (☐ Do not authorize)
- **Signature / date:** Hari K · 2026-07-03

*Signed 2026-07-03: Q-P6-1 and Q-P6-2 are RESOLVED (packet v1.1). The elicitation
runner build and run remain a **separate authorization** to be issued after the
repository hygiene phase completes; conflict-cell construction (§ 3) and the Phase 6
run packet follow, each returning here for the record.*
