# Can the same initial evidence support a good action for everyone?

**Exploratory diagnostic, 18 December 2026.** The pilot, frozen-policy UCI check and supervised search had already been seen. The opening bank marketing demonstration is known. This local plan precedes computing the measurements below. It does not convert the collections into new tests.

## Question

Two columns can look exactly alike to a restricted model. Sometimes the same transformation works well for both. Sometimes no single transformation works well for every member of the group. Count the second situation directly, without depending on the particular language model or trained ranker.

## Cases

Use the original 384 OpenML and 426 UCI single-column evaluation cases separately. Read the measured balanced accuracies of all three alternatives per case. Match across the four agents. Count each unique case only once. Within each source, fold and downstream classifier, partition fields by the task and the allowed header tag. These are the visible schema inputs. Include singleton classes in overall case rates. Give their count separately. The scoring unit is unchanged from the primary study.

## Definition

For action a on field i, let loss(i,a) be 100 times the difference between the best observed balanced accuracy among the three alternatives for i and its score under a. For a prespecified tolerance d in percentage points, the acceptable set is every action with loss at most d. Use the original exploratory tolerance of 0.5 and show 0, 0.1 and 1.0 as sensitivity checks. Numerical ties use a margin of 1e−10 percentage points.

For an input group G the minimum number of misses is the smallest, across the three actions, of the number of fields with loss above d. The group is in conflict if this minimum exceeds zero. Also compute the smallest achievable sum of losses and smallest possible maximum loss. These three criteria can select different actions. A deterministic policy restricted to the same input for every member must choose one common action. A randomized policy with identical action distributions for every member has an expected miss count that is a convex combination of the same three counts. Thus the minimum is a lower bound on expected misses under that restriction on this observed sample. It cannot describe the realized mistakes of every stochastic draw.

We optimize each class separately even across different batches. This grants extra freedom to the hindsight comparator. These are optimistic within-sample minima. They are neither estimates of a Bayes error rate nor population proofs. A policy allowed to see field identities or the outcomes violates the restriction. Each action changes only one column, with other transformations at their defaults. Whole-pipeline behavior is analyzed separately in REFERENCES_PLAN.md.

## Refinement and stability

Repeat each calculation with the existing catalogue flag and the full rounded profile, on every field. Verify that these refinements cannot increase the minimum number of misses, minimum total loss or number of fields in conflicting groups. Group counts themselves need not decrease. Also show how many fields become sole members of a group. A perfect retrospective score after identifying every field is uninformative about generalization. The extra views cost access on all fields.

For a stricter sensitivity check, align each schema cell across its three test folds. For each candidate action, find a member on which that action missed the tolerance in every fold. Count the cell only if every possible action has such a witness. This demands persistent counterexamples, which can differ by action. Repeated folds still share training data. Include the full group denominators.

Report transparent case counts and the equal-source-group mean with the primary weighting. Give an illustrative example with the largest persistent minimum gap, breaking equal gaps by sorted source ID, classifier, task and tag. Never use these outcomes for routing or to tune the tolerance.
