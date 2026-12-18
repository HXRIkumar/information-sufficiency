# Scope changes for guide discussion

**Working title** · Knowing When to Look — measuring the value of limited access to training summaries for tabular preprocessing

**Research question** · Can a frozen ranker tell which columns benefit from letting a model inspect a rounded training profile? The main comparison spends the same number of inspections as uniform selection. A second comparison asks whether the extra computation improves on simple defaults.

## Mapping to the zeroth review

| Original objective | What exists in this release | Decision still needed |
|---|---|---|
| E1 · Estimate sufficiency | A development-only ridge model predicts the change in downstream balanced accuracy from the additional evidence. A separate analysis checks which requests look identical. | Approve a continuous utility estimate in place of the proposed binary sufficiency label. An observed winner is a noisy measurement. |
| E2 · Build a budgeted agent | The local decision gate supports a first action, an optional coarse training profile, a fixed or reduced budget and a fallback. The interface can evaluate a new labeled CSV and export matrices. | The controller uses ordinary Python. Raw sample requests and the proposed LangGraph integration are absent. Decide whether either is required by the academic scope. |
| E3 · Validate the choices | Three grouped outer test folds, two classifiers, a fixed candidate menu, full pipeline refits, matched exact baselines and two source collections. The study measures utility, model preference calibration and abstention. | Review the tolerance, possibility of post-outcome information and required measurement of cost. No calibrated public oracle or human ratings exist. |
| E4 · Test across models | Two Qwen sizes, an IBM Granite checkpoint and a CPU baseline. Transfer of rankings is evaluated on the OpenML pilot. The UCI study keeps all policies fixed. | The historical GPT-4o-mini study was synthetic. It cannot stand in for a new paired public-data cloud arm. No paid model was used. Confirm whether a separate budget and disclosure review are needed. |
| E5 · Publish | An editable discussion draft, printed figures, analysis records, data registers and replication commands are ready. | Agree on the claim, authorship, target journal, current university requirements and any review or disclosure obligations. The April 2027 aim in the original report is a planning target. No submission or acceptance is claimed. |

The original design also discussed outlier handling and type inference. These lie outside this measured candidate set. The first public pilot includes numerical transformation only as a separately labeled sensitivity analysis. The UCI check focuses on encoding and numerical imputation. Neither study makes an inference about general-purpose data preparation.

## What can be defended

- **Method.** Pair schema-only and profile-informed actions on the same held-out observations. For a small budget, compute the exact expected score of a uniformly chosen subset. Compare single-column interventions with whole-pipeline refits.
- **Candidate contribution.** Quantify how much optimism in a hindsight ranking depends on distinguishing inputs that look identical to a restricted decision model. Evaluate a single extra catalogue flag as a separate information-cost intervention.
- **Evidence.** The original learned router did not consistently outperform the simpler alternatives. Data access can help, hurt or change nothing. The project is suitable for a measurement and limitations paper if the literature review and independent checks support that interpretation.
- **Security connection.** Test a narrow data-access boundary, sensitivity to changes in header hints, detection of direct training-label copies and two offline phishing-indicator tables. Do not describe the system as preventing attacks, anonymizing data or proving security in production.

## What should happen after this meeting

1. Record the guide’s decision on the change of endpoint, allowed inputs and acceptable practical difference. Agree on independent data and cost units before collecting more outcome results.
2. Nominate two independent reviewers. Use the [outcome-blind packets](review/README.md) before disclosing the scores. Reconcile disagreements with a written decision record.
3. Ask a teammate to reproduce the release on a second computer. Record environment, checksums and any differences. Treat the two local Python environments as compatibility tests on one machine.
4. Select new sources with real entity or date information appropriate for the confirmed application. A confirmatory study should freeze exclusions, endpoint hierarchy, model revisions, costs and sample size independently of observed wins.
5. Before 9 January 2027, present Sprint 1 evidence, confirm the complete institutional TRL rubric, obtain the signature on the official Project Validation Form and prepare the required templates. The supplied screenshot shows mandatory in-person attendance and institutional dress code. The remaining rubric is cropped.

The included files are research and meeting aids. They do not replace the institution’s forms or confer an official TRL.
