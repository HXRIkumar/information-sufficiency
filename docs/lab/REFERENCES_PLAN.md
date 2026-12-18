# Two exploratory comparisons for the guide

Written on 18 December 2026 after examining the primary and follow-up results. Before testing these two comparisons, a feasibility check verified that every outer training set supports three grouped inner folds. The source outcomes have already been seen. This is an internal analysis plan for explanation, with no independent registration. Preserve the two original study results.

## 1. How does a conventional supervised search compare?

Use the nine OpenML evaluation tables eligible for the main endpoint and the twelve UCI tables. Keep the previous tasks, splits, data cleaning rules and downstream estimators. Report both collections separately. For each outer batch, build a fresh table from its training indices alone. Split this new table with the existing three-fold stratified procedure and seed 8174. Keep exact predictor duplicates together, require all classes on both sides and require complete validation coverage. Stop on error.

For each nominated column, evaluate the three fixed alternatives on each of the three inner folds, leaving every other input at its default. Fit transformations on each inner training set. Select the action with the largest equal-fold mean balanced accuracy. Resolve ties within 1e−12 by menu order, beginning with the default. No search using outer scores. Keep all selections, even when recombining them could be harmful.

Refit on all outer training rows. Check each individual intervention against the original test scores and also measure the joint pipeline. Report balanced accuracy, macro F1 and change from defaults on the same splits. Include sensitivity by classifier and exact counts of inner fits, changes and sources helped or harmed. Average folds and classifiers within source, then sources within group and finally groups equally. Show descriptive group bootstrap intervals as in the pilot. Compare to Qwen3 4B as context. This baseline spends additional training labels and model fits. It is outside the limited-summary policy class. Its inner performance is never presented as final performance.

See [Cawley and Talbot, JMLR 2010](https://jmlr.csail.mit.edu/papers/v11/cawley10a.html) for model selection bias and [the nested cross-validation example](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html) for the evaluation principle.

## 2. Can the inputs distinguish useful allocations for whole pipelines?

Use all four decision models at the original 25% cap on the same two populations. Recover every exact-size subset from the recorded pipeline plans, retaining its multiplicity. Partition requests by their initial task, classifier and closed header tag. Identical contexts must have identical pre-inspection responses. The ranker sees none of the candidate profiles before choosing the complete subset.

A policy invariant to permutations inside each class can choose how many slots to spend per class. Given those counts, it must choose uniformly among all subsets with those counts. Any two such subsets can be converted into each other by a within-class permutation. Thus the best empirical mean among count vectors is an upper reference for any such randomized, single-batch policy on these measured outcomes. This proof requires no additive performance assumption. It does not cover adaptive sequential requests, extra metadata, identifiers, or different action rules. It uses outcomes in hindsight and cannot estimate achievable out-of-sample performance.

Compute the mean over all subsets, the fixed router, the expected router with uniform cutoff tie resolution, the best count-vector mean, and the best individual subset. Where all requests are identical, the count-vector mean must match uniform allocation. Check both optimistic references and the saved original score. Report whole-pipeline percentage point differences by collection and decision model. Supplement the contrast with one extra catalogue flag for each language model. Refining the partition cannot reduce the empirical reference.

These analyses address different questions. Neither introduces a new primary hypothesis or authorizes treating the reused datasets as a fresh test.
