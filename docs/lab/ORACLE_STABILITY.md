# Can the observed winner serve as an answer key?

18 December 2026 · Exploratory diagnostic on the existing primary pilot and UCI follow-up. The original scores, aggregate comparisons and separate information sufficiency analysis have been seen. This plan records the diagnostic before running its counts. There is no independent preregistration.

The December validation proposal uses an oracle to label decisions. A single measured maximum can hide both close alternatives and sampling variation. This check separates within-fold ambiguity, stability across splits and selection using training data only. It does not change the policy, score, roster, threshold or model.

## Units and safeguards

Use all 384 eligible OpenML and 426 UCI single-column cases. Each consists of a column, classification model and outer fold. Each has exactly three candidate balanced accuracies on the same held-out rows. Check the three training-only inner scores and the recorded option selected using them against the nested reference. Align a field by source, column, task and classifier across all three outer folds. Never count the four decision models as four answers.

The two collections are separate. Report raw counts to answer how often something happened in the recorded cases. Also average case proportions within each source, then sources within groups and finally groups equally. Give breakdowns by task and classifier as descriptive checks. Folds share training observations. Counts cannot be used as independent trials or converted into a confirmatory p-value.

## Questions

1. At each tolerance of 0, 0.1, 0.5 and 1.0 percentage points, which actions fall within the tolerance of the observed maximum? Count cases with one, two and three acceptable actions. Use an inclusive boundary with 1e-10 pp numerical slack. The 0.5 point example is retained from the earlier diagnostics. It has no universal or statistical significance.
2. For a given field and classifier, does the same single action stand alone in all three folds? Separately, does any action meet the tolerance in all three? These are different questions. Record when the default meets the tolerance in every fold, and when an alternative consistently qualifies but the default fails every fold.
3. How often does the default meet the tolerance? How often does the action chosen using training-only inner cross-validation meet it? Count how often only one of these two options qualifies. The selected action comes exclusively from the existing nested run. Never use one outer fold to choose a rule for another, since their training observations overlap.

A stable winner here can still be wrong on new data. Multiple acceptable choices may indicate practical indifference, limited precision, or both. A tiny or negative average effect is not proof of equivalence. The checks assess utility under the recorded tasks, not whether the features are semantically valid or available at prediction time. The two independent reviewer packets address that separate question.

## Reproduction

From the project root with the installed environment, run `python -m aura_proto.lab.oracle_stability --out results/diagnostics/oracle-stability.json --check`. Use a fresh output path without `--check` to generate a separate copy. `sufficiency verify` checks the recorded report with the other diagnostics.
