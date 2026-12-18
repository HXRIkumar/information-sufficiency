# Public pilot evidence

Begin with [the guide brief](../docs/briefs/Information-Sufficiency-Guide.pdf). The [replication guide](../docs/lab/REPRODUCE.md) describes how to check these records.

| Path | Contents |
|---|---|
| `records/scores` | One checksummed record per dataset with every held-out candidate score. A checksum only detects accidental edits. |
| `records/large`, `records/small`, `records/granite` | Public column names, allowed requests, coarse profiles, both choices, probability vectors, group assignments, model revision, split digest and cost per source. No private CSV rows. |
| `pilot/study.json` | Trained coefficients, evaluation decisions, scores, matched costs, source effects, ablations, transfer, calibration, fallback and early-stop comparisons. |
| `pilot/actions.csv` | One evaluation case per decision model and scope. The inspected flag and final action refer to the original 25% quota. |
| `pilot/comparisons.csv` | Study-level measurements for all models, scopes, capacities and policies. Random costs are expectations. The display rounds tokens. |
| `pilot/effects.csv` | Realized learned-minus-uniform effects in percentage points for each source group. |
| `pilot/checksums.json` | SHA-256 digests for those four files. |
| `split_checks.csv` | Class support, train/test counts, same-predictor overlap and provenance for the 90 outer splits. |
| `composed/summary.json` and `composed/batches/` | Separate whole-pipeline analysis, including each distinct plan in the matched random allocation set, multiplicities and held-out scores. |
| `diagnostics/metadata.json` | Post-pilot extra flag ranking, fitted coefficients, per-batch changes and whole-plan effects on the original pilot. |
| `external/choices/<agent>`, `external/scores`, `external/batches` | Separate UCI decisions, candidate measurements and scored full pipelines for all 12 tables. Public metadata and derived scores only. |
| `external/summary.json`, `external/actions.csv`, `external/effects.csv` | UCI source estimates for both endpoints, 1,704 model-specific action rows and 96 source contrasts. |
| `diagnostics/audit.json` | How often scores tied, tied-score expectation, reference regret and risk–coverage points. |
| `diagnostics/<agent>.json` | Paired sensitivity to two controlled changes of the closed header hint. |
| `demos/<agent>.json` | Independent application executions on the three bundled examples, one split each. The phishing source overlaps evaluation. |

## Additional checks

- `references/openml`, `references/uci` and `references/summary.json` hold three-fold inner training results, all selected actions, recorded split hashes, outer scores and whole-pipeline symmetry comparisons.
- `diagnostics/sufficiency.json` computes minimum missed acceptable sets and persistent counterexamples per collection. Each field, classifier and fold contributes once.
- `diagnostics/partition.json` gives exact expectations for randomly regrouping columns at the same group sizes. The full-profile comparison assumes access to all summaries.
- `diagnostics/oracle-stability.json` checks the acceptable sets of three actions against the training-only search on the original 810 cases. The 270 field and classifier pairs each span three folds. The `group_rates` entries are fractions between zero and one.
- The [analysis guide](../docs/lab/PAPER.md) distinguishes each endpoint, cost and sampling unit.

## Units

- One case is one requested column × one outer fold × one downstream classifier. The raw research records and CSVs number folds from zero. The viewer counts from one. Six cases for a field are dependent.
- The two study scopes overlap. The primary scope has 384 evaluation cases, with 324 encoding and 60 imputation decisions. The extended scope also includes 306 numerical transformations. It has 690 evaluation cases in total. Related heart datasets share one evaluation group. Only the extended population covers all 30 sources across development and evaluation.
- Values labeled BA or balanced_accuracy are fractions from 0 to 1. The pp suffix means percentage points. Macro F1 is a fraction. Costs count logical forward passes. Each language model answer costs three passes, one per rotation, before memoization. The portable model uses no language-model tokens.
- The 25% cap is rounded down within a dataset, classifier and fold. The main fixed quota uses 72 of 384 eligible requests. The secondary stopping rule skips nonpositive predicted gains. The two variants are distinct.
- The action-level analysis changes one column while using the reference transformations elsewhere. Whole pipelines change several columns at once. Never subtract one of these summaries from the other as though they used the same outcome.
- Uniform inspection is averaged exactly within a batch. Hindsight uses the evaluation outcomes and cannot serve new requests. A nominal bootstrap interval from eight or twelve groups has limited precision.
- Results are exploratory. The original July synthetic work and the preliminary three-dataset feasibility run are separate studies.
