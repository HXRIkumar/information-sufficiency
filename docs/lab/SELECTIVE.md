# Selective action and indistinguishable inputs

**Status** — an exploratory follow-up designed on 18 December after seeing both Qwen comparisons and the portable pilot. The Granite collection had started. This document fixes additional measurements before running them. The original router, source partitions and primary outcome stay unchanged.

## How much can schema evidence distinguish?

For each model, fold and dataset, group requests whose permitted pre-inspection inputs are identical. These inputs are the task, the scoring model and the closed header tag. Each deterministic decision model returns the same distribution within such a group. The tie key carries no learned signal. Compare three expected gains over uniform inspection.

1. Use the existing fitted ranker, averaging uniformly over ties at the cutoff.
2. In hindsight, rank the groups by their mean measured within-group gain. When only part of a group fits, choose uniformly within it.
3. In hindsight, rank individual columns by their realized gains.

The second comparator is an optimistic sample reference. For any group with m members and r identical-input inspections selected uniformly without replacement, the expected total gain is r times its sample mean. Swapping a slot from a lower-mean group to a higher-mean group increases that expectation. This gives the maximum on the observed batch among policies exchangeable within each declared input group. It does not bound arbitrary ID-dependent choices or policies with different inputs. Optimizing on one observed fold can exaggerate the attainable advantage. If all inputs in a batch coincide, no exchangeable ranking improves on uniform selection in expectation.

## When should the agent decline its own proposal?

After the usual routing step, compare the selected action with the task's fixed default. If they agree, keep it. Otherwise use only the proposal, task, classifier and whether the agent inspected the column. For this exact tuple collect one mean advantage of the proposal over the default per development source group. Mark an override as supported only when at least three groups proposed it and the mean remains strictly positive after dropping each one of those groups in turn. This is a stability screen. It has no probabilistic guarantee. With insufficient support, abstain and use the fixed default. For the portable baseline, collect development proposals from the leave-one-source-group-out models. For the LLMs use the fixed model choices. Never include evaluation scores in the support table.

Report every refusal, final utility including fallback, accepted coverage and accuracy conditional on acceptance. Include the original router and the all-default baseline so declining everything is visible. The inspection budget already spent remains charged. Add this screen to the live CSV flow as an optional comparison, separately from the original router. This simple rule deliberately trades specificity for inspectable evidence. It is an additional hypothesis, without evidence of general safety.

## Transfer

Use each frozen Qwen and Granite router on the other models’ initial choices. Under the same capacity, measure each ranking against the target model's own expected random gain. Use identical source assignments. Neither choice models nor regressors are refit. Report every pair. The comparison tests transfer across decision models, conditional on the same small source sample.
