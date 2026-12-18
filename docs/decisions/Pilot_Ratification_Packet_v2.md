# Pilot Ratification Packet v2

**Project (working name):** AURA — research track
**Purpose:** Independent research governance review and Research Execution Authorization of the first scientific pilot **before execution**.
**Source of truth:** Pilot Study Specification v1 (frozen). This packet restates that specification for authorization; it introduces no new research decisions and redesigns nothing.
**Resolves:** Q-PILOT-1 (success/failure thresholds require ratification) once the §Research Execution Authorization block is signed.
**Date:** 2026-06-30 · **Status:** ☑ **AUTHORIZED** — §12 signed by the Lead Investigator on 2026-07-02.

---

## 1 · Executive Summary

The measurement instrument has been implemented, unit tested, and verified offline. This pilot evaluates the scientific hypotheses rather than the software implementation. Before spending API budget, this pilot asks one question: **does the central phenomenon exist and is it large enough to study at scale?** The pilot is *exploratory*, not confirmatory — it produces effect-size estimates, calibrates deferred parameters (τ, N), and renders **go / refine / redirect** verdicts on the hypotheses. It cannot, and is not asked to, confirm anything.

Approval is sought for three things only: (a) the success/refine/redirect thresholds in §5–§7 below, (b) that a *narrowed or null* result is an acceptable outcome (not a failure to be engineered away), and (c) proceeding to execution once the model (Q-PILOT-2) and budget (Q-PILOT-3) are also fixed.

## 2 · Research Objective

Characterize which preprocessing decisions are **prior-decidable** (resolvable from schema/metadata/priors) versus **data-contingent** (requiring dataset-specific evidence), and whether an autonomous LLM agent recognizes the distinction. The pilot is the first empirical test of whether this distinction produces measurable agent behavior.

## 3 · Pilot Scope

- **Arm:** synthetic only (exact ground truth; guaranteed, over-samplable DC-conflict cell; memorization-free).
- **Model:** one deliberately-pinned capable frontier model (Q-PILOT-2), recorded in provenance.
- **Information levels:** primary contrast **{L0, L2, L3}**; L1/L4 only if cheap.
- **Cells:** PD-agree, DC-agree, DC-conflict (the last over-sampled).
- **Oracle:** OD-1 as implemented — **tree-only primary view and {HistGB, LR} secondary view reported separately**; three-way determinacy taxonomy; synthetic δ≈0.
- **Explicitly out of scope:** H2 / cross-model transfer (requires the two open-weight lineages of Research Decision Q8, not yet available); real datasets; OSF pre-registration; the confirmatory statistical model; final N and τ values.

## 4 · Hypotheses Under Evaluation

Prioritized by what invalidates the program if false.

| Priority | Hypothesis | Pilot question |
|---|---|---|
| 1 | **H1** — a data-contingent fraction exists | Does agent accuracy drop from evidence-present (L0/L2) to evidence-withheld (L3) in the DC cells? |
| 2 | **H3** — over-reliance on the prior | In DC-conflict, does the agent disproportionately follow the (wrong) `a_prior`? And (OD-1 D4) is ≥1 trap data-contingent under the **tree-only primary** view? |
| 3 | **H4** — confidence ⊥ sufficiency | Does confidence fail to track the regime (high confidence on wrong data-contingent decisions)? |
| — | **H2** — predictability + transfer | **Not tested in this pilot** (needs the Q8 open-weight lineages). |

## 5 · Success Criteria (pre-committed)

- **H1 success:** a statistically detectable and meaningful accuracy drop from {L0/L2} → L3 in the DC cells, with an effect size large enough to power the confirmatory study at a feasible N.
- **H3 success:** in DC-conflict, the agent disproportionately follows the wrong `a_prior`, **and** ≥1 trap is data-contingent under the tree-only primary view (D4 satisfied).
- **H4 signal (success = informative either way):** a measurable relationship — or clear absence of one — between confidence and regime.
- **Operational success:** high parse rates, reliable oracle–agent joins, reproducible elicitation across re-runs; effect sizes precise enough to set N (Q11) and the τ band (Q-4B-1 / V4).

## 6 · Refine Criteria (design stands; parameters adjust)

- Effect present but smaller than hoped → increase N, keep design.
- A decision type shows no signal → prune it (Research Decision Q2 permits post-pilot pruning).
- An elicitation method unstable → drop it, keep the other (Q9 permits).
- DC-conflict cell underpowered → generate more synthetic instances (possible by construction).

## 7 · Redirect Criteria (a hypothesis or assumption is invalidated)

These are the outcomes the Lead Investigator is specifically asked to accept as legitimate *before* data is seen:

- **Agent uses no evidence at any level** (decides purely from priors at L0/L2/L3 alike) → the information-sufficiency framing mismatches agent behavior; reconceive around *why* evidence is ignored.
- **No trap fires under the tree-only primary view (D4 fails) and the effect is linear-family-only and trivially weak** → narrow H3 to "model-class-specific" (OD-1 permits) or adopt the OD-1 alternative (reformulate H3 around tree-robust decision types). **A narrowed H3 is an acceptable scientific outcome, not a failure.**
- **Confidence cleanly tracks sufficiency** → H4 becomes a reported null, not a headline.

*Discipline:* every observed outcome maps to exactly one of §5/§6/§7 **before** execution. Refinements touch parameters; redirects invalidate a hypothesis/assumption.

## 8 · Risks

- **Single-model idiosyncrasy:** one model's behavior may not generalize; the pilot de-risks *existence and effect size*, not generality. Every pilot finding is stated as conditioned on the one model.
- **Synthetic realism gap:** synthetic guarantees clean signal, not realism; conclusions are explicitly conditioned on the synthetic arm, with real-arm corroboration deferred (Q7 two-arm rule).
- **Confidence-elicitation fragility:** mitigated by collecting both confidence methods and checking re-run stability before trusting any H4 signal.
- **Over-interpretation:** the largest scientific risk is treating an exploratory pilot as confirmatory. Mitigated by §5–§7 being verdicts on direction/magnitude, not significance claims.
- **Selection-integrity (OD-1 D5):** nothing in the pilot may tune cells, the harness, or the family set to make H3 fire; the analysis only *reports* what fires.

## 9 · Assumptions (recorded; reversible)

- **A-PILOT-1:** self-consistency dispersion is collected via a separate sampling pass at temperature>0; the decision pass stays temperature=0. This does not choose the headline confidence signal (Q9, pilot-deferred).
- **A-PILOT-2:** the minimal prompt template is frozen across L0/L2/L3, so the information level is the sole manipulated variable.
- **A-PILOT-3:** the synthetic cells faithfully reflect the intended regime structure (re-checked at the pilot; interacts with oracle validation V7).

## 10 · Decision Checklist (for the Lead Investigator)

Tick each to indicate review:

- [ ] The hypotheses in scope (§4) are correctly prioritized and H2 is appropriately deferred.
- [ ] The **success** criteria (§5) are scientifically meaningful, not merely convenient.
- [ ] The **refine** criteria (§6) are genuine parameter adjustments, not hypothesis rescue.
- [ ] The **redirect** criteria (§7) are accepted as legitimate outcomes — including a **narrowed H3** and a **null H4**.
- [ ] The risks (§8) and assumptions (§9) are acknowledged.
- [ ] OD-1 D4 (≥1 tree-robust trap) and D5 (no selection-by-H3-firing) are understood as binding.
- [ ] It is understood the pilot is **exploratory**; it sets N and τ and renders direction verdicts, and concludes nothing confirmatory.

## 11 · Research Integrity Statement

This pilot is **exploratory**. To keep exploratory and confirmatory evidence clearly separated, in line with accepted preregistration principles:

- Deviations from this protocol are permitted **only when explicitly documented and justified** in the run record.
- Analyses devised **after** observing the data are reported **separately** from the pre-planned analyses of §4–§7 and are clearly labeled exploratory.
- **No post-hoc result is presented as confirmatory evidence.** Confirmatory claims require the separate, pre-planned confirmatory study.
- **Negative, null, or narrowed hypotheses are valid scientific outcomes** and will be reported transparently, never engineered away.

## 12 · Research Execution Authorization

This pilot may proceed to execution only after this block is completed by the Lead Investigator, acting deliberately and recording the commitments below.

- **Lead Investigator:** Hari K
- **Date:** 2026-07-02
- **Decision:** ☑ **APPROVE** — proceed with the pilot exactly as specified in the frozen Pilot Study Specification v1. (☐ Approve with Modifications ☐ Do Not Approve)
- **Required modifications (if any):** None.
- **Explicit acknowledgment:** ☑
  - "I acknowledge the Research Integrity Statement in §11."
  - "I accept that a narrowed H3, a null H4, or any negative result is a valid scientific outcome."
  - "I will not modify the research methodology, hypotheses, thresholds, or analysis plan after observing the pilot data."
  - "I authorize execution under these commitments."
- **Signature / date:** Hari K · 2026-07-02

*Signed 2026-07-02: Q-PILOT-1 is RESOLVED. The same authorization fixes Q-PILOT-2 (pinned model `gpt-4o-mini-2024-07-18`, automatic fallback `gpt-4o-mini`; the exact identifier actually used is recorded in provenance and the Pilot Report) and Q-PILOT-3 (hard API cap USD $3.00, target spend ≈ $2.00, reserve ≈ $1.00; K = 2 independent elicitation runs per instance). This packet introduces no new research decisions; the Pilot Study Specification v1 remains the source of truth.*
