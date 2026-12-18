# Research Decision OD-1 — Downstream Model-Family Strategy and Oracle Correctness Policy

**Status:** Versioned research decision. Supersedes the downstream-family choice recorded in Oracle Design v1 §5 and tracked in Q-4B-3, and the earlier draft of this decision. Requires dated changelog entry in Research Decisions and clarifying amendments (by cross-reference, not rewrite) to Oracle Design, Methodology, Experiment, and Research Specifications.
**Date:** 2026-06-27
**Supersedes:** the downstream-family choice recorded in Oracle Design v1 §5 and tracked in Q-4B-3; resolves Q-4B-5, Q-4B-6.
**Origin:** Empirical results during oracle synthetic-arm implementation (Q-4B-5, Q-4B-6).

## Epistemic legend
Statements are tagged: **[FACT]** established and evidenced; **[DECISION]** a design choice; **[ASSUMPTION]** taken as given, to be checked; **[LIMITATION]** a disclosed cost or boundary of the claim.

## Background (what prompted this)
- **[FACT]** Gradient-boosted trees and random forests are invariant to monotonic feature transformations (they split on rank order). Consequently the oracle cannot assign a unique correct `transform` decision under a tree-only family set (Q-4B-5).
- **[FACT]** Tree models handle integer-coded categorical features natively; empirically, on the synthetic cells, `leave_as_numeric ≈ one_hot` under trees across the tested cardinalities, and there is no tested cardinality where `one_hot` is correct *and* `leave_as_numeric` is incorrect under trees (Q-4B-6).
- **[FACT]** Oracle Design v1 §11 (T1) already defines `a*` relative to the downstream procedure 𝔇 and names downstream-model dependence as a validity threat to be controlled via heterogeneous families. Family-relativity is therefore not new to this decision; it was implicit in the frozen design.
- **[ASSUMPTION]** The synthetic cells are a faithful enough construction that the above tree behavior reflects a real property of tabular learners, not a generation artifact. To be re-checked at the pilot (interacts with V7).

## Decision
**[DECISION] D1 — Heterogeneous downstream family set.** The oracle's standard downstream family set is one nonlinear and one linear family:
- Primary: **HistGradientBoosting** (nonlinear; transform- and encoding-robust).
- Secondary: **L2-regularized Logistic Regression**, run inside a **fixed, declared, out-of-scope preprocessing harness** — a minimal encoding+scaling step that is identical across all candidate decisions, is never itself the decision under test for that instance, and is recorded in provenance as part of 𝔇.
- **RandomForest is removed** from the correctness-defining set (a second tree contributes correlated, not complementary, evidence). It may be retained only as an optional, separately-reported robustness probe, never as a family that defines `a*`.

**[DECISION] D2 — Two analysis views, tree-only primary.** Results are reported in two views:
- **Primary (model-robust) analysis:** correctness computed under the **primary family alone** (HistGradientBoosting). This is the headline analysis.
- **Secondary (heterogeneity) analysis:** correctness computed under the heterogeneous set {HistGB, LR}, used to surface model-class-dependent decisions.
A decision that is data-contingent under *both* views is a robust-core finding; a decision that is data-contingent only under the secondary view is reported as **model-class-dependent** and explicitly conditioned.

**[DECISION] D3 — Family-relative correctness with a three-way determinacy taxonomy.** `a*` and the acceptable set are computed per family. Under the secondary analysis an instance is:
- **globally determinate** iff determinate under both families *and* their acceptable sets agree;
- **model-dependent (family-divergent)** iff the families diverge — either both are determinate but their acceptable sets differ, OR exactly one family is determinate while the other is indeterminate;
- **indeterminate** iff neither family discriminates.
No family is privileged as ground truth; **family divergence is a reported experimental outcome**, not noise or a tiebreak.
Clarified 2026-06-27 (Q-OD-1): the "exactly one family determinate" case is classified model-dependent, consistent with "family divergence is a reported outcome."

**[DECISION] D4 — H3 pre-registration constraint.** Before the pilot, the decision-types H3 will test are pre-registered, and **at least one H3 trap must be data-contingent under the primary (tree-only) analysis.** H3 may not rest *solely* on cases that are data-contingent only under the linear family. If the pilot shows no trap is data-contingent under the primary analysis, H3 is reported as narrowed to "model-class-specific" rather than re-engineered.

**[DECISION] D5 — Family-set selection criterion.** The family set is justified on heterogeneity and standardness grounds, decided before the pilot. **"Does H3 fire?" is barred as a selection criterion**, and this prohibition is recorded.

## Scientific justification
- Two tree families share the exact invariances that render the `transform` and integer-coded-`encoding` decisions inconsequential; their agreement gives false confidence about cross-model robustness. A nonlinear+linear pair spans the scaling/encoding/linearity sensitivity axes with **interpretable, decision-attributable** sensitivities, which is what an oracle that must attribute correctness to a *specific* decision requires.
- Logistic regression is preferred over distance-based learners (k-NN, RBF-SVM): distance-based models are sensitive to all preprocessing simultaneously (diffuse, non-attributable) and add hyperparameter fragility, whereas L2-LR is the canonical, low-arbitrariness linear tabular baseline whose sensitivities map cleanly onto the transform and encoding decisions.
- The tree-only-primary ordering (D2) is the structural safeguard against the circularity objection: any phenomenon that appears *only* after adding the linear family is, by construction, secondary and explicitly conditioned, so the contribution cannot rest on a learner chosen to produce it.

## Trade-offs
- **Gain:** `transform` and `encoding` decisions become observable where they have consequences; cross-model robustness becomes a genuine check; H3 becomes testable while retaining a model-robust spine.
- **Cost:** a declared linear-model harness must be designed, fixed, and reported; the determinate-instance population changes and must be re-characterized; some findings carry an explicit family-set conditioning.

## Risks and mitigations
- **Circularity ("learner chosen to make H3 fire").** Mitigated by D2 (tree-only primary), D4 (≥1 tree-robust trap), D5 (selection-criterion prohibition).
- **Harness contamination.** Mitigated by D1 (harness fixed, identical across candidates, out-of-scope, provenance-recorded; part of 𝔇, not the decision space).
- **Population/pre-registration drift.** Mitigated by versioning + pilot re-characterization of the determinate population (V7) before any confirmatory analysis.

## Limitations (disclosed, frozen)
- **[LIMITATION]** "Data-contingent" is conditioned on the downstream family set; under the secondary analysis it means "contingent given {HistGB, LR}." This conditioning is a boundary on the external generality of H1/H2/H3 claims and is reported as such, not as a feature.
- **[LIMITATION]** The integer-coded-categorical conflict (the original H3 example) is **model-class-dependent**: it is largely robust (inconsequential) under tree models and surfaces under linear models. The paper reports this explicitly.
- **[LIMITATION]** `transform`-decision correctness is meaningful primarily because the linear family is scale-sensitive; under trees it is inconsequential. Reported as a family-relative finding, not a universal one.
- **[LIMITATION / open alternative]** A cleaner-but-narrower path exists (reformulate H3 around decisions data-contingent under trees, retaining the two-tree oracle and avoiding family-relativity entirely). OD-1 was chosen to preserve the richer experimental design *while* enforcing a tree-robust spine via D2/D4; a committee could legitimately prefer the narrower path. Recorded as an acknowledged alternative, not a hidden one.

## Scope
Applies to the oracle's downstream procedure 𝔇 and the correctness/determinacy/reporting policy. Does **not** alter the research question, the unit of analysis, the information ladder, the existence of H1–H4, the leakage guard, τ semantics, or any non-oracle module. Synthetic arm uses δ≈0 (exact) as before.

## Effect on existing specifications
- **Research Decisions:** add as OD-1 with dated changelog; mark the prior downstream-family choice (Oracle Design v1 §5 / Q-4B-3) superseded; mark Q-4B-5 and Q-4B-6 resolved by OD-1.
- **Oracle Design (§5, §11/T1):** clarifying + versioned amendment — family set is nonlinear+linear with a declared linear harness; correctness is family-relative with the three-way determinacy taxonomy; family divergence is a reported outcome.
- **Methodology (§15):** versioned amendment — statistics accommodate the three-way determinacy category; the determinate-instance population is pilot-characterized; primary vs secondary analysis views are distinguished.
- **Experiment Specification (E-3/H3):** versioned amendment — H3 expectation reframed to "conflict regime may be model-class-dependent; the agent failure of interest is failure to recognize model-dependence/data-contingency"; D4 pre-registration constraint added; family-divergence reported in the relevant tables/figures.
- **Research Specification:** clarifying annotation — H3 scope sentence notes model-class-dependence; the information-sufficiency thesis is unchanged.

## Classification
A versioned research decision requiring clarifying amendments to frozen documents. Not a pure clarification (it changes the determinate-instance population and H3's scope) and not a redesign (no hypothesis, research question, or methodology structure changes). Freeze OD-1; amend the named documents by dated cross-reference; do not rewrite their frozen bodies.

## Final recommendation
Freeze OD-1 as stated, contingent on D2 (tree-only primary analysis), D4 (≥1 tree-robust H3 trap, pre-registered), and D5 (selection-criterion prohibition) being treated as non-negotiable, and on the disclosed limitations being carried verbatim into the affected specs. Pilot-validate the new determinate-instance population (V7) and the conflict regime before any confirmatory run.
