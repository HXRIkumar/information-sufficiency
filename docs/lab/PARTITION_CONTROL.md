# Control for distinguishing fields by accident

**Exploratory follow-up.** We saw the decline in measured conflicts in the full-profile condition and the high number of singleton cells. We specified this control after seeing those counts, before computing the following expectations. It uses the same subjects and outcomes. The analyses remain descriptive.

## Alternative explanation

More detailed inputs can separate columns even if the detail contains no transferable information. In the extreme, a random unique identifier for every column lets a hindsight rule look perfect. The deployed model never receives such IDs. This control asks how much of the measured compatibility could be explained by splitting groups into smaller parts of exactly the observed sizes.

Condition on each original schema group and fold separately. For the flag and profile views, preserve the sizes of all of its refined cells. Imagine assigning the columns to those cells uniformly at random, independent of their outcomes. A cell of size m receives a uniformly chosen m-subset of the n original columns. Evaluate the mean minimum number of misses over all such subsets. Multiply by the number of cells of that size and sum across sizes. Apply the same procedure to the minimum sum of losses. Linearity of expectation gives the exact expected total even though memberships of different cells depend on one another. All cells are small enough to enumerate every needed subset.

Report the observed and random-partition minima using raw counts and the previously specified source-group weights. Use all four tolerances in SUFFICIENCY_PLAN.md. A positive difference of random minus observed means fewer retrospective misses than random splitting at this resolution. It does not imply that a trained model can use the evidence, that operational performance would improve, or that the difference is statistically significant. No claim of a randomized data-generating mechanism or a valid permutation test.
