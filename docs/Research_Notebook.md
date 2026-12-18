# Research Notebook

**Project Name:** AURA (Working Title)
**Research Goal:** Identify and build a novel, publishable IEEE-level research contribution in trustworthy autonomous data engineering.
**Status:** Living document — updated as each milestone completes. Phase 1 (literature review) recorded below.

> **Phase discipline.** This notebook is documentation, not ideation. No final research direction is proposed here, and AURA is not redesigned. Idea generation and scoring happen in Phase 3.

### Evidence-tagging legend

Every substantive claim is tagged so facts are never confused with interpretation:

- **[FACT]** — supported by the reviewed literature; carries a source marker.
- **[OBSERVATION]** — an interpretation or pattern drawn from the reviewed material, not a direct literature claim.
- **[HYPOTHESIS]** — a proposed but unverified claim (e.g. that a gap is genuinely novel); must be validated before being treated as fact.
- **[ASSUMPTION]** — taken as given without direct evidence; should be checked.

Source markers (e.g. *[arXiv]*, *[OpenReview]*) are provisional and must be expanded into full citations — tracked in Section 2.

---

# 1. Literature Review

> Subsections 1.1–1.3 were touched only lightly in Phase 1 and are flagged where evidence is insufficient. Subsections 1.4–1.8 are well-developed.

## 1.1 Classical AutoML

### Summary
Recorded in the gap analysis as a very mature field with extremely high competition and almost no remaining white space. No primary-literature review was conducted in Phase 1; only the saturation assessment exists. **[OBSERVATION]**

### Key Findings
* Needs further literature review.

### Limitations
* As a research target it is saturated; entry is discouraged on competition grounds. **[OBSERVATION]**

### Open Problems
* Needs further literature review.

## 1.2 LLM-based AutoML

### Summary
Recorded as a rapidly growing area with high competition and only a small remaining white space. Detail beyond this positioning was not gathered. **[OBSERVATION]**

### Key Findings
* The space is active and crowded. **[OBSERVATION]**
* Further specifics: Needs further literature review.

### Limitations
* Small white space; a new LLM-AutoML system is a weak standalone contribution. **[OBSERVATION]**

### Future Work
* Needs further literature review.

## 1.3 Data Preparation

### Summary
Covered by multiple surveys and frameworks; treated in the gap analysis as a high-competition, weak standalone direction. Within data-science-agent research, preprocessing is one of the most heavily studied lifecycle stages. **[FACT]** *[arXiv]*

### Key Findings
* Research concentrates on preprocessing, visualization, feature engineering, and modeling, while problem understanding, domain reasoning, deployment, and monitoring receive far less attention. **[FACT]** *[arXiv]* (see 1.8, Open Problem 4)

### Limitations
* As a standalone topic it is crowded; "LLM chooses preprocessing" is a common pattern with limited novelty. **[OBSERVATION]**

### Open Problems
* Underexplored adjacent stages (business understanding, deployment, monitoring) — detailed in 1.8.

## 1.4 Trustworthy AI

### Summary
Trustworthy-AI frameworks define *what* should be measured for trust but provide comparatively few concrete mechanisms for *verifying* autonomous decisions. Most frameworks are general rather than domain-specific. **[FACT]** *[MIT AI Risk]*

### Key Findings
* Trust is decomposed into dimensions such as transparency, explainability, accountability, safety, fairness, calibration, and reliability. **[FACT]** *[MIT AI Risk]*
* There is **no universal trust score**; each paper operationalizes trust differently. **[FACT]** *[arXiv]*
* The absence of a standard trust metric is a candidate research opportunity. **[HYPOTHESIS]**

### Limitations
* Frameworks specify measurement targets but offer fewer verification mechanisms for autonomous, end-to-end decisions. **[FACT]** *[MIT AI Risk]*
* Generality: most trust/verification frameworks are not tailored to a specific workflow such as data engineering. **[FACT]** *[arXiv]*

### Open Problems
* A standardized trust metric for autonomous decisions, and domain-specific trust layers (see 1.8, Open Problems 1 and 10).

## 1.5 Verification

### Summary
Verification asks whether an LLM-generated *decision* (e.g. a preprocessing choice) is actually correct — distinct from how the LLM is used. It is a family of methods at different maturity levels, and the field is trending toward **hybrid** approaches in which the LLM is grounded with external evidence rather than trusted alone. **[FACT]** *[arXiv]*

### Key Findings
* Verification methods and their maturity **[FACT]** *[arXiv]*:

| Method | Mechanism | Maturity |
|---|---|---|
| Rule-based | Check outputs against predefined rules/constraints | Mature |
| Formal | Convert outputs to logical specifications; verify mathematically | Mature in safety-critical domains |
| Symbolic | Symbolic reasoning / theorem proving | Emerging |
| Simulation-based | Test plans in a simulator before execution | Widely used in robotics |
| LLM-as-a-Judge | A second LLM critiques the first | Common but debated |
| Hybrid | LLM reasoning + rules / simulation / formal methods | Fast-growing |

* Most data-science agents implement planning, tool use, reflection, and code generation, but **few include an explicit verification stage before execution**, relying on reflection or human oversight instead. **[FACT]** *[arXiv]*
* Verification architectures observed **[FACT]** *[arXiv]*:

| Pattern | Flow | Strength | Limitation |
|---|---|---|---|
| A — Rule-based | LLM → decision → constraint checker → execute | Schema/type checks; blocks illegal ops | Cannot verify reasoning |
| B — LLM judge | Planner → judge → repair → execute | Iterative quality improvement (shown in robotics planning) | Verifier is still an LLM |
| C — Formal | LLM → logic → formal checker → execute | Strong guarantees | Hard; mostly robotics/safety |
| D — Hybrid | LLM → reason → rules → simulation → verifier → execute | Balances flexibility and guarantees | Higher complexity |

* **Reflection ≠ verification:** reflection is the LLM checking itself; verification is independent evidence checking the LLM. The two are routinely conflated. **[OBSERVATION]**

### Limitations
* Independent verification is much rarer than self-reflection for data-science agents. **[FACT]** *[arXiv]*
* Per-pattern weaknesses as tabled above (e.g. LLM-judge verifiers inherit LLM unreliability; formal methods are costly). **[FACT]**

### Open Problems
* Verification is comparatively well-developed for robotics/planning but under-served for **tabular data-science workflows**. **[OBSERVATION]**
* Pre-execution detection of leakage, bias, and invalid feature engineering (see Section 5, G3).

## 1.6 Evaluation Metrics

### Summary
Evaluation of LLM-based data-science *agents* is fragmented and underdeveloped; the field is shifting from model-level metrics (accuracy, F1, precision) toward **agent-level** metrics. Surveys explicitly call for holistic, scalable evaluation beyond task success. **[FACT]** *[arXiv]*

### Key Findings
* Eight evaluation dimensions, with literature-emphasis strength (5 = strongest) **[FACT]** *[arXiv]*:

| # | Dimension | What it measures | Emphasis |
|---|---|---|---|
| 1 | Task performance | Accuracy, F1, ROC-AUC, execution / pipeline success — *did it finish?* | 3 / 5 |
| 2 | Reliability | Success across repeated runs, stability, variance, error recovery | 5 / 5 |
| 3 | Calibration | Whether stated confidence matches probability of correctness | 5 / 5 |
| 4 | Trustworthiness | Composite (transparency, explainability, accountability, safety, fairness, calibration, reliability) | 5 / 5 |
| 5 | Robustness | Behaviour under noise, missing values, outliers, schema/prompt changes | 5 / 5 |
| 6 | Reproducibility | Same seed/prompt/tools → same result | 5 / 5 |
| 7 | Safety | Hallucination, unsafe actions, constraint violations, leakage, tool misuse | 4 / 5 |
| 8 | Human evaluation | Human judgement of explanation quality, usefulness, correctness, trust | 4 / 5 |

* Papers typically evaluate performance *or* reliability *or* safety, but rarely combine them into one unified evaluation framework for data-science agents. **[FACT]** *[arXiv]*

### Limitations
* No agreed definition of "good"; metrics vary across papers, preventing comparison. **[FACT]** *[arXiv]*
* Reproducibility is rarely measured properly. **[FACT]** *[arXiv]*

### Open Problems
* A unified, agent-level evaluation framework for autonomous data engineering. **[HYPOTHESIS]** (novelty unvalidated)
* Metrics for decision quality and for abstention (see Section 5, G6–G7).

## 1.7 Benchmarks

### Summary
The benchmark ecosystem has grown quickly and spans four categories: general-agent → data-science → trust/verification → evaluation frameworks. Building "another benchmark" is therefore a weak contribution; existing benchmarks can instead serve as evaluation substrates. **[OBSERVATION]** (See Section 3 for per-system detail.)

### Key Findings
* **General-agent benchmarks** (AgentBench, GAIA, WebArena, OSWorld, SWE-bench) measure task completion, not reasoning trustworthiness or data-science decision correctness. **[FACT]** *[arXiv]*
* **Data-science benchmarks**: DSBench (466 analysis + 74 modeling tasks; Kaggle, ModelOff) *[OpenReview]*; DataSciBench (cleaning/analysis/modeling, uncertain ground truth, realistic prompts) *[arXiv]*; InfiAgent-DABench (data-analysis agents) *[InfiAgent]*. **[FACT]**
* **Trust benchmarks**: TrustBench evaluates trust dimensions and can verify agent actions before execution, in a general-agent setting. **[FACT]** *[arXiv]*
* **Evaluation frameworks** (DeepEval, RAGAS, LangSmith, LangFuse) are general-purpose and not tailored to autonomous data-engineering workflows. **[FACT]** *[Alopatenko]*
* Coverage map **[FACT]**:

| Benchmark | Task success | Trust | Verification | Data science | Reproducibility |
|---|---|---|---|---|---|
| AgentBench | Yes | Limited | No | No | Limited |
| DSBench | Yes | No | No | Yes | Limited |
| DataSciBench | Yes | No | No | Yes | Limited |
| TrustBench | Yes | Yes | Partial | No | Partial |
| SWE-bench | Yes | No | No | No | Limited |

### Limitations
* No single benchmark integrates data science + verification + trust + reliability + reproducibility. **[OBSERVATION]**
* Benchmarks measure task completion, not whether a preprocessing decision was scientifically correct. **[FACT]**

### Open Problems
* Whether an integrated data-science + trust + verification benchmark is genuinely missing. **[HYPOTHESIS]** (TrustBench partly occupies this space; novelty unvalidated)
* Recommended posture: evaluate any new contribution on DSBench/DataSciBench rather than build a new benchmark. **[OBSERVATION]**

## 1.8 Open Problems

### Summary
Synthesis of what authors themselves state is unsolved across 2025–2026 surveys and papers. **[FACT]**

### Key Findings — the ten recurring open problems
1. **Trust is missing.** A 2025 survey reports the large majority of LLM-based data-science systems lack explicit trust, safety, or governance mechanisms. **[FACT]** *[arXiv]*
2. **Evaluation is fragmented.** No agreement on what "good" means; calls for unified evaluation. **[FACT]** *[arXiv]*
3. **Verification is weak.** Most systems run *generate → execute*; few add independent verification. **[FACT]** *[arXiv]*
4. **Business understanding is neglected.** Problem understanding, domain reasoning, deployment, monitoring are underexplored. **[FACT]** *[arXiv]*
5. **Deployment & monitoring.** Among the least-supported lifecycle stages. **[FACT]** *[arXiv]*
6. **Reproducibility.** Stochastic reasoning yields different pipelines across runs. **[FACT]** *[arXiv]*
7. **Human collaboration.** Shift from replacing the data scientist to deciding when to ask for human help; many surveys recommend human-in-the-loop. **[FACT]** *[arXiv]*
8. **Data governance.** Industry analyses blame poor data quality/governance/metadata more than weak models. **[FACT]** *[TechRadar]*
9. **Scientific evaluation.** A 2026 paper argues existing benchmarks are ill-suited to scientific workflows and calls for reliability/safety/security evaluation. **[FACT]** *[arXiv]*
10. **Domain-specific trust.** Most trust/verification frameworks are general, not domain-specific. **[FACT]** *[arXiv]*

* Frequency of future directions across the reviewed literature (5 = appears repeatedly) **[FACT]**:

| Direction | Emphasis | Direction | Emphasis |
|---|---|---|---|
| Trustworthiness | 5 / 5 | Explainability | 4 / 5 |
| Robust evaluation | 5 / 5 | Governance | 4 / 5 |
| Reliability | 5 / 5 | Human–AI collaboration | 4 / 5 |
| Reproducibility | 4 / 5 | Better prompts | 1 / 5 |
| Verification | 4 / 5 | Better UI | 0 / 5 |

### Limitations
* These are the *community's* stated gaps; whether any is genuinely novel white space for this project is unverified. **[HYPOTHESIS]**

### Open Problems
* Carried forward and consolidated in Section 5.

---

# 2. Important Papers

⚠️ The Phase 1 review used short source markers, not full citations. Titles/authors/venues are largely not yet recorded; expand before the proposal stage. Where a year was not stated, it is marked "Not recorded — needs further literature review."

| Work (as described) | Year | Contribution | Limitations | Why it matters | Source |
|---|---|---|---|---|---|
| Survey of LLM-based data-science agents | 2025 | Identifies trust, governance, explainability, and robust evaluation as unsolved; reports most systems lack trust mechanisms | Survey-level; no new system | Establishes the central trust gap | *[arXiv]* |
| Survey(s) of LLM-agent evaluation | Not recorded | Argues evaluation is fragmented; calls for holistic, scalable evaluation | Survey-level | Motivates a unified evaluation framing | *[arXiv]* |
| Trustworthy-AI framework(s) | Not recorded | Defines trust dimensions to measure | Fewer concrete verification mechanisms | Grounds the trust vocabulary | *[MIT AI Risk]* |
| AI-assisted verification (e.g. hardware security) | Not recorded | Combines LLM reasoning with formal/simulation/external evidence | Different domain | Supports the hybrid-verification direction | *[arXiv]* |
| Robotics Planner–Judge loop | Not recorded | Iterative critique/refinement of plans before execution | Verifier is another LLM; robotics domain | Template for a verification loop | *[arXiv]* |
| Trustworthy LLMs for scientific applications | 2026 | Existing benchmarks ill-suited to science; calls for reliability/safety/security evaluation | Scientific-workflow scope | Supports domain-specific evaluation | *[arXiv]* |
| DSBench | Not recorded | 466 analysis + 74 modeling tasks (Kaggle, ModelOff); evaluates data-science agents | No trust/verification; limited reproducibility | Usable evaluation substrate | *[OpenReview]* |
| DataSciBench | Not recorded | Cleaning/analysis/modeling with uncertain ground truth, realistic prompts | No trust/verification | Usable evaluation substrate | *[arXiv]* |
| InfiAgent-DABench | Not recorded | Benchmark for data-analysis agents | Task-focused; space is crowded | Evidence of data-science-benchmark saturation | *[InfiAgent]* |
| TrustBench | Not recorded | Trust dimensions + pre-execution action verification | General agents, not data-science-specific | Closest competitor to a trust-benchmark idea | *[arXiv]* |

*Keep adding papers here throughout the project, and replace each source marker with a full citation (authors, title, venue, year, DOI/URL).*

---

# 3. Competitor Analysis

## Existing Systems

"Competes with us?" is judged against the **candidate** trust/verification/evaluation direction (not a committed one). All competition judgments are **[OBSERVATION]**.

| System | Purpose | Strengths | Weaknesses | Competes with us? |
|---|---|---|---|---|
| DSBench | Benchmark for data-science agents | Large, realistic task set (Kaggle, ModelOff) | No trust/verification; limited reproducibility | Yes — as evaluation substrate, not as same contribution |
| DataSciBench | Benchmark for data-science tasks | Cleaning/analysis/modeling; realistic prompts; uncertain ground truth | No trust/verification | Partial — overlaps on data-science axis |
| InfiAgent-DABench | Benchmark for data-analysis agents | Focused on analysis agents | Crowded; task-completion focus | Partial |
| TrustBench | Trust evaluation + pre-execution action verification | Closest to trust + verification combined | General agents, not data-science-specific | Yes — closest competitor |
| AgentBench | General agent capability benchmark | Multi-domain | Not trust- or data-science-specific | No |
| GAIA / WebArena / OSWorld / SWE-bench | General agent / web / OS / software benchmarks | Strong task realism in their domains | No trust/verification; not data-science decisions | No |
| DeepEval | Evaluation framework | Hallucination, faithfulness, answer quality | General-purpose | Partial — as tooling, not contribution |
| RAGAS | Retrieval evaluation framework | Retrieval, grounding, faithfulness | RAG-oriented; general | No |
| LangSmith / LangFuse | Observability/eval tooling | Traces, execution, latency, failures | General-purpose; not data-engineering-specific | No |

**Positioning observation.** Rather than competing with these systems, the stronger posture would be to address a problem they *expose but do not solve* — the correctness, verifiability, reliability, and trust of the *decisions* themselves. **[HYPOTHESIS]** (requires novelty validation)

---

# 4. Evaluation Matrix

> Purpose: to compare research ideas head-to-head once they exist. **Not yet populated** — formal idea generation and scoring is Phase 3. Rows below are the candidate directions carried from the literature synthesis (detail in Section 6); all scores are deliberately left as "TBD" because the source provides no defensible scores and none may be invented.

**Scoring conventions (to apply in Phase 3):** Novelty 1–10 · Difficulty Low/Medium/High · IEEE Chance Low/Medium/High · Risk Low/Medium/High · Status Active/On hold/Rejected.

| Idea / Direction | Novelty | Difficulty | IEEE Chance | Risk | Status |
|---|---|---|---|---|---|
| Evaluation framework for autonomous data engineering | TBD | TBD | TBD | TBD | Candidate — not evaluated |
| Verification layer for LLM data-engineering agents | TBD | TBD | TBD | TBD | Candidate — not evaluated |
| Trust metrics for autonomous data science | TBD | TBD | TBD | TBD | Candidate — not evaluated |
| Reliability & reproducibility framework | TBD | TBD | TBD | TBD | Candidate — not evaluated |
| Human-escalation / abstention mechanisms | TBD | TBD | TBD | TBD | Candidate — not evaluated |

*Needs further literature review and Phase 3 ideation before any cell is filled.*

---

# 5. Research Gaps

> None of these is **confirmed** yet: each requires a dedicated novelty check against 2025–2026 work before it can be relied on. "Gap confidence" = confidence the gap exists in the literature; "Novelty confidence" = confidence it is unclaimed white space. All are **[HYPOTHESIS]** until validated.

### Gap G1 — No dedicated verification framework for LLM-generated preprocessing pipelines
* **Description:** Verification is stronger in robotics/planning than in tabular data science.
* **Evidence:** Verification review (1.5); benchmark coverage map (1.7). *[arXiv]*
* **Potential contribution:** A verification layer specific to data-engineering decisions.
* **Confidence:** Gap — Medium · Novelty — Low (unvalidated).

### Gap G2 — No standardized trust score for autonomous data-science decisions
* **Description:** Trust is measured differently in every paper; no accepted metric.
* **Evidence:** Trustworthy-AI review (1.4); evaluation review (1.6). *[arXiv]* *[MIT AI Risk]*
* **Potential contribution:** A standard, calibrated trust metric for preprocessing decisions.
* **Confidence:** Gap — Medium–High · Novelty — Low.

### Gap G3 — No pre-execution verification of leakage / bias / invalid feature engineering
* **Description:** Little work checks, *before execution*, for target leakage, train/test leakage, statistical bias, or invalid feature engineering.
* **Evidence:** Verification review (1.5). *[arXiv]*
* **Potential contribution:** A risk-analysis stage that runs before pipeline execution.
* **Confidence:** Gap — Medium · Novelty — Low.

### Gap G4 — Independent verification (vs self-reflection) is rare
* **Description:** Reflection is common; independent evidence-based verification is not.
* **Evidence:** Verification review (1.5); Open Problem 3 (1.8). *[arXiv]*
* **Potential contribution:** An independent verifier decoupled from the generating agent.
* **Confidence:** Gap — Medium · Novelty — Low.

### Gap G5 — No unified evaluation framework for LLM data-engineering agents
* **Description:** Existing work combines at most one or two of {data science, verification, trust, reliability, reproducibility}.
* **Evidence:** Evaluation review (1.6); benchmark coverage map (1.7). *[arXiv]*
* **Potential contribution:** An integrated agent-level evaluation methodology.
* **Confidence:** Gap — Medium · Novelty — Low (TrustBench overlap noted).

### Gap G6 — No metric for preprocessing decision quality
* **Description:** Systems evaluate final task completion, not whether the decision was scientifically correct.
* **Evidence:** Benchmarks (1.7); evaluation (1.6). *[arXiv]*
* **Potential contribution:** A decision-quality metric distinct from task success.
* **Confidence:** Gap — Medium · Novelty — Low.

### Gap G7 — No standard for abstention
* **Description:** "Should the agent have declined to decide?" — systems force an answer.
* **Evidence:** Evaluation (1.6); benchmarks (1.7). *[arXiv]*
* **Potential contribution:** An abstention/escalation criterion and metric.
* **Confidence:** Gap — Low–Medium · Novelty — Low.

### Gap G8 — Little measurement of decision consistency / reproducibility across runs
* **Description:** Same dataset/prompt/agent can yield different pipelines; rarely measured.
* **Evidence:** Verification (1.5); evaluation (1.6); benchmarks (1.7); Open Problem 6 (1.8). *[arXiv]*
* **Potential contribution:** A consistency/reproducibility metric for preprocessing decisions.
* **Confidence:** Gap — Medium–High · Novelty — Low–Medium.

### Gap G9 — Deployment, monitoring, continuous validation under-supported
* **Description:** Among the least-supported lifecycle stages for data-science agents.
* **Evidence:** Open Problems 4–5 (1.8). *[arXiv]*
* **Potential contribution:** A post-deployment monitoring/validation layer.
* **Confidence:** Gap — Medium · Novelty — Low.

### Gap G10 — Domain-specific trust/verification layers are scarce
* **Description:** Most trust/verification frameworks are general, not tailored to data engineering / scientific workflows.
* **Evidence:** Open Problem 10 (1.8); Trustworthy-AI review (1.4). *[arXiv]*
* **Potential contribution:** A domain-specific trust layer — must be distinguished from general frameworks.
* **Confidence:** Gap — Medium · Novelty — Low.

---

# 6. Research Ideas

> **Not yet generated.** The entries below are *candidate directions* the evidence points toward, carried over from the Phase 1 synthesis and recorded for Phase 3. They are **not** proposed, evaluated, or committed ideas. Analytical fields are intentionally left as "Needs further literature review"; they will be completed during Phase 3 idea generation and validation. **[OBSERVATION]**

## Candidate Direction 1
* **Title:** Evaluation framework for autonomous data engineering
* **Research Question:** Needs further literature review.
* **Novelty:** Needs further literature review (fragmented evaluation suggests headroom; unvalidated).
* **Pros / Cons / Risks / Reviewer Concerns:** Needs further literature review.
* **Status:** Candidate — not evaluated.

## Candidate Direction 2
* **Title:** Verification layer for LLM data-engineering agents
* **Research Question:** Needs further literature review.
* **Novelty:** Needs further literature review (verification exists elsewhere, less so for this domain; unvalidated).
* **Pros / Cons / Risks / Reviewer Concerns:** Needs further literature review.
* **Status:** Candidate — not evaluated.

## Candidate Direction 3
* **Title:** Trust metrics for autonomous data science
* **Research Question:** Needs further literature review.
* **Novelty:** Needs further literature review (no accepted standard; TrustBench overlap to assess).
* **Pros / Cons / Risks / Reviewer Concerns:** Needs further literature review.
* **Status:** Candidate — not evaluated.

## Candidate Direction 4
* **Title:** Reliability & reproducibility framework
* **Research Question:** Needs further literature review.
* **Novelty:** Needs further literature review (important and underdeveloped; unvalidated).
* **Pros / Cons / Risks / Reviewer Concerns:** Needs further literature review.
* **Status:** Candidate — not evaluated.

## Candidate Direction 5
* **Title:** Human-escalation / abstention mechanisms
* **Research Question:** Needs further literature review.
* **Novelty:** Needs further literature review (narrower scope; unvalidated).
* **Pros / Cons / Risks / Reviewer Concerns:** Needs further literature review.
* **Status:** Candidate — not evaluated.

---

# 7. Decision Log

> Records major decisions and their evidence so the rationale is recoverable later. Dates reflect Phase 1 of the literature review and should be backfilled with exact dates. Each entry is a recorded decision, not a research claim.

### Decision #1 — Reject "LLM-only preprocessing" as the contribution
* **Reason:** Crowded, saturated research area.
* **Evidence:** Multiple 2025–2026 surveys; gap analysis (LLM-AutoML and data preparation = high competition, small white space). *[arXiv]*
* **Date:** Phase 1 (exact date to be confirmed).
* **Status:** Active.

### Decision #2 — Do not build a new benchmark
* **Reason:** The benchmark ecosystem is already saturated; existing benchmarks can serve as evaluation substrates instead.
* **Evidence:** Benchmark review (1.7) — DSBench, DataSciBench, InfiAgent-DABench, TrustBench. *[OpenReview]* *[arXiv]*
* **Date:** Phase 1.
* **Status:** Active.

### Decision #3 — Do not pursue Classical AutoML or privacy (DP) alone as standalone directions
* **Reason:** Classical AutoML is very mature; DP alone is insufficient without an additional novel element.
* **Evidence:** Gap analysis (Section 7 of the prior synthesis; reflected in 1.1).
* **Date:** Phase 1.
* **Status:** Active.

### Decision #4 — Shift framing toward the layer *around* the pipeline (verification / evaluation / trust / reliability)
* **Reason:** Identified gaps concentrate around the pipeline rather than in preprocessing itself.
* **Evidence:** Recurrence of trust/verification/evaluation/reproducibility gaps across milestones (1.4–1.8; Section 5).
* **Date:** Phase 1.
* **Status:** Active but **provisional** — this is a direction, not a committed contribution. **[HYPOTHESIS]**

### Decision #5 — Evidence-first process: engage the AI assistant for design only after the evidence base is complete, and validate each proposed direction against the literature before implementation
* **Reason:** Avoid building on assumptions; reduce risk of pursuing an already-published idea.
* **Evidence:** Methodology agreed in Phase 0.
* **Date:** Phase 0–1.
* **Status:** Active (process decision).

---

# 8. Final Research Direction

> **Intentionally left empty.** To be filled only after Phase 3 (idea generation) and a dedicated novelty-validation step. Do not complete during the literature-review phase.

## Problem Statement
Needs further literature review.

## Research Question
Needs further literature review.

## Hypothesis
Needs further literature review.

## Expected Contribution
Needs further literature review.

## Proposed Method
Needs further literature review.

## Evaluation Plan
Needs further literature review.

## Target Venue
Needs further literature review.

---

*End of current revision (Phase 1 complete). Update the Decision Log (Section 7) and source markers (Section 2) as work progresses; add new findings under their relevant subsection rather than starting a new document.*
