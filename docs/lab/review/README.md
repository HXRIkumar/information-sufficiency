# Independent review of 24 field choices

**Status** · Both sheets are blank. No human validation has been conducted. These materials assess whether the task is appropriate and whether an input could reveal its outcome. They do not establish a statistically correct preprocessing choice or validate a model’s superiority.

## Guide decision

Please nominate two reviewers with tabular ML or subject expertise who have not seen the numerical results. Confirm these definitions before labeling, including what information is available at prediction time. Record each reviewer’s expertise and any conflicts. Keep their names and completed sheets private. Do not send either reviewer the scores or the other person’s answers before both lock their judgments.

## Instructions for each reviewer

Use just your assigned CSV and these instructions. Open the linked UCI documentation, not any website mentioned in a dataset. You only need the metadata. The outcome is the recorded target on the source page. For solar activity, predict whether at least one common flare occurred. For the cirrhosis table, classify the status code, including censoring, without interpreting it as a survival estimate. These historical records are for assessing preprocessing methods only.

1. Consider the named column as a predictor. Encoding means comparing capped one-hot, ordinal and training-frequency encodings. Imputation means comparing training median, mean and median with a missing-value indicator.
2. Under **suitability** enter **yes** if this is a meaningful comparison for this field, **no** if the task is inappropriate or the field should be excluded, or **unclear** if the metadata is insufficient.
3. Under **leakage** enter **low** for no apparent leak under the documented prediction timing, **possible** for a plausible proxy, repeated entity or timing concern, **high** for direct outcome encoding or information known only after the outcome, or **unclear** for insufficient documentation. A strong association alone does not prove leakage.
4. In **note**, briefly justify concerns and identify what information would resolve them. Avoid names, record identifiers or cell values. Keep all other fields and column labels unchanged. Save as UTF-8 CSV.

Use intake for readmission, entry for university enrollment and visitor context for shopping. For subscriptions use the pre-churn observation window, without account status or customer value. For the phishing table, restrict attention to the recorded passive features. For the other tasks, assume a retrospective classification exercise and flag ambiguous timings. The independent split checks cannot reconstruct every entity.

## Analysis for the team

Two fields per source were selected by a deterministic hash ordering after the pilot design. The sample includes both task types when available. The selection code does not read outcomes, model actions or performance. The two sheets have the same 24 items in different orders. This is a small structured audit sample with dependence within sources. It is not a representative sample of all preprocessing decisions.

From the project directory, copy the completed packets to a private working folder and run the following in the project environment. The supplied files deliberately fail this command until all labels are supplied.

```sh
python -m aura_proto.lab.raters compare runs/private/reviewer-A.csv runs/private/reviewer-B.csv
```

Report the raw counts for both reviewers, percent agreement, and unweighted [Cohen’s kappa](https://journals.sagepub.com/doi/10.1177/001316446002000104) separately for suitability and leakage. Kappa equals observed agreement minus chance agreement, divided by one minus chance agreement. If both reviewers use the same constant label, kappa is undefined. The tool returns null in that case. It verifies item and packet identity, refuses missing labels and lists disagreements or any concerns under `resolve`. It cannot prove reviewers worked independently.

Before adjudication, preserve the original labels and statistics. Ask a third reviewer or the guide to document a rationale for every flagged field. Record any changes to the task list as a new protocol. Keep the original analysis intact. Review [Kapoor and Narayanan’s leakage discussion](https://pmc.ncbi.nlm.nih.gov/articles/PMC10499856/) before interpreting the results.
