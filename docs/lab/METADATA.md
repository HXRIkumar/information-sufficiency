# One extra catalogue flag

This is an exploratory analysis defined after viewing the public pilot, the sensitivity of header hints and initial tie diagnostics. The main endpoints and the deployed gate remain unchanged. The aim is to choose what to test on new sources, with no claim that these datasets provide independent confirmation.

## Question and design

Would a single task-specific yes/no flag per field make indistinguishable requests easier to rank? Compare all three pinned language models in the primary encoding and imputation population. Keep their choices before and after inspection fixed. The new flag goes only to a separate ridge ranking model, never into either LLM prompt.

- For encoding, set the bit if more than two levels appear in the training fold. For imputation, set the bit when the original rounded training missingness is at least 10%. A suppressed summary returns zero. The imputation threshold is on the rounded profile. There is no search over thresholds.
- Use the same group weights, development sources, ridge penalty, fixed hash tie-break and per-batch floor of 25%. Add the interaction of the flag with the known task and classifier to the schema features. Keep the original fitted policy as a comparator. Preserve original priorities for a zero-information control.
- Measure the number of batches indistinguishable before and after the added flag. Upper references use observed improvements with exchangeability inside identical visible contexts. Report group-weighted balanced accuracy differences in percentage points from uniform selection and from the original policy, the latter with a descriptive source-group bootstrap interval. Average tied priorities as a sensitivity analysis. Report counts of changed inspection slots.
- Reuse the exhaustive action-plan scores in the completed pipeline experiment for each corresponding subset. Check that a matching plan exists, including the original policy. The new analysis needs no fresh downstream fits.

## Cost and use

We derive flags retrospectively from stored training-only profiles for all fields. This simulates an organization where an approved catalogue already holds them. The extra access is one bit per nominated field and training split, reusable for both classifiers, in addition to the selected profiles. Constructing flags from scratch would inspect every training field. The result cannot be interpreted as matching the original access cost, or as enforcing privacy. The workbench for new CSV files still uses the original schema-only ranking.
