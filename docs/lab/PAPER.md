# When is a training summary worth revealing?

## Information sufficiency for tabular preprocessing under a fixed inspection budget

Working research draft · Hari K and R Santosh Kumaar · Department of Computing Technologies, SRM Institute of Science and Technology, Kattankulathur · Batch B75 · Guide Dr. C. N. Subalalitha

This draft is for discussion. The team should verify all citations, authorship, data terms, code and numerical claims before submission. The study has no external preregistration or independent reviewer ratings.

### Abstract

We study whether a decision model can select which columns merit a closer look before choosing their preprocessing transformations. For each column, we pair a decision made from limited schema information with one made after seeing a coarse training-only profile. We measure how both choices affect downstream classification on the same held-out rows. Our pilot uses 30 OpenML tables, including nine eligible evaluation tables in eight source groups for the primary analysis. With a per-batch limit of 25%, a Qwen3 4B policy scored 0.0323 percentage points below uniform inspection in the single-column comparison. On twelve further UCI tables with frozen policies, the difference was +0.0102 points. Simple defaults scored slightly higher in both. We study which columns can be distinguished from the information supplied, enumerate all equal-quota whole-pipeline allocations, and compare richer evidence with arbitrary partitions of identical sizes. Even random distinctions can make retrospective decisions look better. The results motivate a more careful distinction between the information available, the ability to use it, and the benefit of paying for access.

## 1. Motivation and related work

Suppose six categorical fields have the same task, classifier and anonymized header hint. The model could request a summary for one of them. One field benefits from frequency encoding while another is better left one-hot encoded. The policy must decide before seeing these effects. We ask three questions.

1. Can any common action perform well enough for every column with the same visible evidence?
2. Does the decision model actually change its action in a beneficial direction when given more information?
3. Can a policy allocate a limited number of requests better than uniform selection? Do individually promising changes work well together?

Existing research limits the novelty claims available to us.

| Precedent | Contribution relevant to our study | Difference to investigate |
|---|---|---|
| [Joren et al., Sufficient Context, ICLR 2025](https://arxiv.org/abs/2411.06037) | Studies whether available context supports an answer in retrieval-augmented generation. | Replace answerability with a set of transformations meeting a downstream utility tolerance. |
| [Fan et al., DeepPrep, 2026](https://arxiv.org/abs/2602.07371) | Builds preparation pipelines using execution feedback. | Hold the action menu fixed and isolate acquisition of one additional training summary. |
| [Bilalli et al., Intelligent assistance for data pre-processing](https://www.sciencedirect.com/science/article/pii/S0920548916302306) and [Li et al., DiffPrep](https://arxiv.org/abs/2308.10915) | Recommend or optimize preprocessing choices. | Evaluate the marginal benefit of acquiring evidence, with a fixed quota. No direct performance comparison to these systems is claimed. |
| [Covert et al., ICML 2023](https://proceedings.mlr.press/v202/covert23a.html) and [Ong et al., RouteLLM](https://arxiv.org/abs/2406.18665) | Study dynamic feature acquisition and cost-sensitive routing. | The unit acquired here is one profile for one preprocessing decision, before fitting a downstream classifier. |
| [Dash and Liu, Artificial Intelligence 2003](https://www.sciencedirect.com/science/article/pii/S0004370203000791) | Count inconsistent labels among observations indistinguishable under a feature subset. | Permit multiple acceptable actions. Test conflicts that persist across folds and use matched random groups to expose hindsight optimism. |
| [Nguyen et al., AutoDP-LLM, 2026](https://arxiv.org/abs/2610.05369) | Applies language-model preprocessing to intrusion-detection datasets. | Our defensive example concerns restricting inputs to the decision model and testing historical indicators. No operational security effectiveness is measured. |

The candidate contribution is the combination of a paired measurement protocol, exact replay of interchangeable columns for complete pipelines, set-valued acceptability and a random grouping control. The underlying consistency and acquisition ideas have precedents. This targeted search cannot establish priority.

## 2. Public-data protocol

The original project used controlled synthetic tasks. This investigation adds public-data experiments. It retains the question of information sufficiency while replacing a proposed binary label with observed utility differences. The [scope comparison](SCOPE.md) identifies changes requiring guide review.

**Sources.** We assigned 17 OpenML datasets to development and 13 to evaluation. The primary tasks were available in 14 development sources (570 cases) and nine evaluation sources (384 cases). Two related heart tables share a source group. A case is a field, outer fold and classifier. The 384 cases cover 64 fields, 324 encoding decisions and 60 numerical imputation decisions. An extended 690-case analysis adds numerical transformations and reuses all primary decisions. It is a sensitivity check. The full pilot sampled 45,704 rows.

The [UCI follow-up](HOLDOUT.md) used 19,557 rows from twelve additional tables. Its 53 categorical and 18 naturally incomplete numerical fields gave 426 cases. We kept the ranking parameters, thresholds, candidate menus and checkpoints fixed. UCI data were selected and inspected for suitability before measuring performance. The samples were purposive. Do not pool their effects with OpenML or assume that different repository names guarantee independent populations.

**Sampling and splits.** We sampled up to 3,000 rows per table using seed 8173. Each sampled row appeared in one of three stratified test folds. Exact predictor duplicates remained together. We verified zero exact predictor-group overlap in the 90 OpenML and 36 UCI splits. For UCI 296 and 967 we also kept one observation per patient and normalized host respectively before sampling. No raw URL was used as a feature. Shared owners, repeated entities without IDs, hidden post-outcome features and overlapping datasets can remain. These are historical classification benchmarks.

**Action menu.** For categories the choices are one-hot encoding capped at 32 categories, sorted ordinal coding or training frequency. For numerical imputation they are median, mean or median with a missingness indicator. The extended pilot adds standardization, signed logarithms and Gaussian quantiles, with median filling. The first option per task is the default. All transformations fit on training rows. The candidate menu is deliberately limited. Relevant benchmarks include [Pargent et al. on encoding](https://link.springer.com/article/10.1007/s00180-022-01207-6) and [Pérez-Lebel et al. on imputation](https://academic.oup.com/gigascience/article/doi/10.1093/gigascience/giac013/6568998).

**Decision models.** Qwen3 4B Instruct 2507 was primary. Qwen3 0.6B, Granite 3.3 2B Instruct and a non-language-model ridge baseline were sensitivity checks. Local 4-bit checkpoints used MLX. Language models scored the three answer letters under three cyclic permutations of their positions. We aligned actions and averaged these restricted probabilities. A schema request includes the known task, downstream model and one of eight header tags. The richer view adds rounded training statistics such as missingness and a category-count band. No raw cells or target values enter either prompt. The local data loader and scorer process full training and evaluation rows. The budget concerns profile disclosure to the model. It provides no formal privacy guarantee.

**Scoring and training.** The downstream estimators were class-balanced logistic regression and histogram gradient boosting with 60 iterations, at most 15 leaves and early stopping disabled. Every single-column intervention kept all other columns at their defaults. For each model a ridge regressor of penalty 10 was fitted to development-only differences in balanced accuracy between summary and first actions. Predictors include task, model, hint, initial action, probabilities, interactions and order agreement. Development groups receive equal total weight. The CPU decision model uses cross-fitted development predictions for training the ranker. None of the four decision models was trained with evaluation labels. The local procedure measured both views for every case offline. A separate gate could reproduce exactly the selected subset by requesting only its permitted summaries.

## 3. Comparators and endpoints

For a batch of *n* fields from the same table, classifier and fold, the primary ranking uses *k* = floor(*n* / 4) profiles. It breaks ties by a fixed case hash. Rounding explains the aggregate 72/384 and 84/426 counts. The primary comparator is uniform sampling of exactly *k* fields without replacement. For single changes each field has inclusion probability *k/n*. Its expected score is the initial score plus *k/n* times the score difference between the two views. Linearity gives the exact expectation even though selections are dependent.

For full pipelines we enumerate every size-*k* subset, refit the complete pipeline for each distinct action plan and weight it by its number of subsets. The comparison includes 1,794 candidate subsets per decision model across 54 primary pilot batches and 666 across 72 UCI batches. Subsets are averaged within each batch. We then weight folds and classifiers equally within a source, sources equally within a related group and groups equally in the final average. For single interventions we first average eligible fields within the batch. Source-group percentile intervals resample entire groups 10,000 times with fitted policies fixed. They are descriptive, especially with only eight or twelve groups. [Demšar (2006)](https://www.jmlr.org/papers/v7/demsar06a.html) motivates dataset-level comparisons. Our interval procedure is a study choice.

**Why balanced accuracy?** It is the unweighted mean recall across classes, so a rare class contributes as much as a common class. [Brodersen et al. (2010)](https://kaybrodersen.github.io/publications/Brodersen_2010b_ICPR.pdf) describe this metric. [Neutatz et al. (2022)](https://link.springer.com/article/10.1007/s13222-022-00413-2) used it to study AutoML and data cleaning. Secondary [macro F1](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html) averages the harmonic mean of precision and recall for each class. Both measures were used to assess imputation strategies by [González-Garay and Macias-Toro (2026)](https://www.mdpi.com/2073-431X/15/11/762). These precedents support scoring downstream classification. They cannot validate our quota, tolerance or ranking policy.

We also compare the schema choice, unrestricted inspection, a profile rule, the lowest-confidence choices, ablations, defaults and optimistic hindsight. Hindsight uses the evaluation outcomes and is unavailable prospectively. The task-specific fallback keeps an unsupported proposal at its default. Paid APIs are unnecessary. The experiment records disclosure counts, forward passes and input tokens before caching. These are different units and should not be combined into an unqualified cost claim.

## 4. Results

| Collection and endpoint | Defaults | Schema only | Uniform | Learned | All profiles | Learned − uniform, pp | Descriptive 95% interval, pp |
|---|---:|---:|---:|---:|---:|---:|---:|
| OpenML · one column | 73.1292% | 73.1111% | 73.1206% | 73.0883% | 73.1543% | −0.0323 | −0.0612 to −0.0050 |
| OpenML · full pipeline | 73.1292% | 72.9358% | 73.0466% | 72.7728% | 72.4610% | −0.2738 | −0.4471 to −0.0865 |
| UCI · one column | 69.1962% | 69.1818% | 69.1577% | 69.1678% | 69.0465% | +0.0102 | −0.0165 to +0.0346 |
| UCI · full pipeline | 69.1962% | 69.1007% | 68.9664% | 68.9874% | 68.2137% | +0.0209 | −0.1390 to +0.1722 |

All cells refer to Qwen3 4B or matched baselines. Differences use unrounded scores. The pilot single-column macro F1 was 0.7169 for the learned policy and 0.7175 for defaults. The corresponding UCI values were 0.6641 and 0.6644. We find no consistent advantage over defaults. This does not establish statistical equivalence.

In the pilot a profile changed 194 of 384 actions. Among these, 77 improved balanced accuracy and 78 reduced it. Thirty-nine changes left it unchanged. Of the 72 cases actually selected, four improved, nine deteriorated and 59 tied. On UCI the 84 inspected cases yielded nine improvements, eleven declines and 64 ties. In the OpenML bank marketing example, six fields had identical visible inputs. With logistic regression on the first fold, inspecting V2 gave 71.838% balanced accuracy while V11 gave 68.910%, against 71.178% under defaults. This is an illustration from the observed data.

### How much of the result is due to ties?

In 24 of 54 pilot batches and 24 of 72 follow-up batches, every field had the same initial evidence. Any policy invariant to permutations within such a batch selects the same distribution as uniform sampling if it always fills its quota. The realized hash tie-break can do better or worse. Averaging the primary router over all compatible cutoff ties changed its whole-pipeline difference from −0.2738 to −0.1342 points on OpenML and from +0.0209 to −0.0085 points on UCI.

More generally, group fields with identical visible inputs. Fix the number of inspections in each group. Every allowable subset with those counts can be obtained from any other by a permutation within the groups. A policy invariant under these permutations must assign the same probability to those subsets. Its expected score is therefore a mixture of the means for each feasible count vector. The largest such mean is an optimistic empirical reference even when preprocessing operations interact. The result assumes a simultaneous selection step and does not cover adaptive sequential disclosure, arbitrary field identifiers or new actions. See the [proof and protocol](REFERENCES_PLAN.md).

| Qwen3 4B · whole pipeline, pp above uniform | OpenML | UCI |
|---|---:|---:|
| Fixed learned ranking | −0.2738 | +0.0209 |
| Learned ranking with tied choices averaged | −0.1342 | −0.0085 |
| Best count-vector mean in hindsight | +0.3948 | +0.2998 |
| Best count-vector mean with a catalogue flag | +0.6948 | +0.3271 |
| Best individual subset in hindsight | +1.7613 | +0.6516 |

The flag distinguishes more than two observed training categories, or rounded training missingness of at least 10% for a numerical task. It is charged as one bit on every field. Computing it from scratch requires access to every training field. It improved the learned single-column result by 0.0207 points in the pilot and 0.0063 points on UCI. Removing ambiguous inputs alone did not yield a consistent advantage over defaults.

### Supervised comparator

After seeing the two main results, we ran a higher-access comparison. On every outer training fold we tried all three actions individually over three new inner folds, selected each field’s best mean balanced accuracy and tested the combined plan on untouched outer rows. This consumed 2,466 inner fits on OpenML and 2,772 on UCI. It changed 163 and 161 default actions respectively. Single-column results were 73.1183% and 69.2065%. Whole pipelines scored 72.7900% and 69.1805%. The search can see training labels and incurs extra computational cost. Its decisions are fixed before outer evaluation, following the separation motivated by [Cawley and Talbot (2010)](https://jmlr.csail.mit.edu/papers/v11/cawley10a.html). This is a univariate search, so it need not optimize interactions.

### How often is the oracle unambiguous?

The highest score on held-out rows is an optimistic reference. Its identity may depend on which rows happened to be tested. In a [retrospective check](ORACLE_STABILITY.md), we kept every choice within a stated gap of the highest balanced accuracy on each outer fold. We then aligned the same field and classifier across its three test folds. A clear repeat winner must be the **only** acceptable action in each fold, and the same action each time. A shared action only needs to be acceptable in all three.

| Gap in percentage points | Multiple acceptable choices, OpenML | Multiple acceptable choices, UCI | Clear repeat winners, OpenML | Clear repeat winners, UCI |
|---|---:|---:|---:|---:|
| 0 | 182 / 384 | 185 / 426 | 6 / 128 | 10 / 142 |
| 0.1 | 193 / 384 | 211 / 426 | 5 / 128 | 8 / 142 |
| 0.5 | 257 / 384 | 275 / 426 | 0 / 128 | 4 / 142 |
| 1.0 | 304 / 384 | 357 / 426 | 0 / 128 | 1 / 142 |

At 0.5 points, 78 of 128 pilot field and classifier pairs and 98 of 142 UCI pairs had at least one shared action. A lack of a clear winner can therefore coexist with a usable choice. In just two pairs per collection a fixed alternative qualified on every split while the default failed on every split. These counts refer to one column at a time. They give no assurance about combinations.

The training-only nested search met the half-point margin in 275 of 384 and 318 of 426 cases. Defaults qualified in 275 and 326. The identical pilot totals mask 47 cases where only the search qualified and 47 where only the default qualified. The corresponding UCI counts were 36 and 44. With source groups weighted equally, the qualification rates for search and defaults were 74.32% and 74.85% in the pilot and 75.16% and 76.97% on UCI. These are rates of meeting a margin, distinct from the classifier accuracy measured above.

The 0.5-point margin is illustrative. Close scores may arise from true similarity or limited test resolution. Fold training sets overlap, and the choices share test observations. None of these counts establishes statistical equivalence or provides independent ground-truth labels. We use observed performance differences as the endpoint and retain the acceptable sets as a diagnostic. The [recorded breakdown](../../results/diagnostics/oracle-stability.json) also reports each task and classifier separately.

### Confidence and fallback

At the exploratory 0.5-point tolerance, 72.9% of the pilot’s initial 4B choices were acceptable. The restricted softmax gave a Brier score of 0.2279, ten-bin expected calibration error of 0.1489 and failure-detection AUROC of 0.5042. AUROC near 0.5 indicates little ability to rank failures. Brier score measures mean squared probability error. Calibration error measures the weighted absolute gap between confidence and observed acceptance in each bin. See [Brier (1950)](https://viterbi-web.usc.edu/~shaddin/teaching/cs699fa17/docs/Brier50.pdf), [Guo et al. (2017)](https://proceedings.mlr.press/v70/guo17a.html) and [Xiong et al. (2024)](https://arxiv.org/abs/2306.13063). These restricted probabilities do not directly estimate the downstream event. The tolerance and uncertainty diagnostics are exploratory.

A fallback based on development support declined 64 of 94 nondefault proposals. Coverage was 83.3% of all 384 decisions, counting proposals already equal to the default as accepted. Final balanced accuracy including fallback was 73.1292%. A separate positive-gain stopping check spent 21 inspections and scored 73.109%. [Selective classification](https://arxiv.org/abs/1705.08500) motivates reporting risk together with coverage. Neither experiment certifies a safe abstention threshold.

## 5. Can the same visible input support a common choice?

We defined this analysis after studying the routing results. We use a loss set to avoid treating every measured winner as unique. For column *i* and action *a*, define the shortfall

$$
L_i(a) = 100 \left(\max_b BA_i(b) - BA_i(a)\right).
$$

A choice is acceptable when the shortfall is at most the tolerance δ. Within a classifier, source and fold, group fields by their task and initial hint. For any such group *G*, the fewest misses a policy restricted to one common action could achieve on these observations is

$$
M_\delta(G) = \min_a \sum_{i\in G} \mathbf{1}\{L_i(a)>\delta\}.
$$

A conflict occurs when the intersection of acceptable action sets is empty. The minimum is then positive. A randomized policy that has the same marginal action probabilities for every member has an expected number of misses equal to a weighted mean of the three counts. That mean cannot fall below the smallest count. This refers to the expectation, even if some lucky draws perform better. Optimizing each group independently grants hindsight and cannot estimate the deployable error rate.

### An important control

A unique random identifier per column would remove every retrospective conflict without predicting anything. For each initial group of *n* columns, consider a refined cell of size *m*. Under a uniform reassignment preserving every cell size, each size-*m* subset is equally likely to occupy that cell. We average the minimum over all of those subsets and sum across the cells. Linearity gives the exact expected total despite the dependence between memberships. We designed this control after seeing the unadjusted counts. It is a descriptive reference, with no permutation p-value.

| Collection and evidence for every field | Groups | Singleton cases | Groups in conflict | Fewest misses at 0.5 pp | Expected misses with size-matched random groups |
|---|---:|---:|---:|---:|---:|
| OpenML · hints | 108 | 30 | 24 | 33 / 384 | — |
| OpenML · hints and flag | 164 | 68 | 23 | 30 / 384 | 27.63 |
| OpenML · hints and full rounded profile | 346 | 322 | 3 | 3 / 384 | 3.10 |
| UCI · hints | 156 | 66 | 26 | 35 / 426 | — |
| UCI · hints and flag | 204 | 102 | 25 | 33 / 426 | 28.53 |
| UCI · hints and full rounded profile | 390 | 356 | 4 | 4 / 426 | 3.90 |

Raw counts show how often an input pattern is ambiguous. Equal-source-group minimum rates were 6.70% and 8.46% with hints alone, and 0.47% and 0.93% with full profiles. The latter require access to every candidate column. The similarity between full profiles and the random partition control warns against interpreting fewer retrospective conflicts as transferable predictive benefit.

| Allowed shortfall | OpenML minimum misses with hints | UCI minimum misses with hints | Persistent OpenML conflicts | Persistent UCI conflicts |
|---|---:|---:|---:|---:|
| 0 pp | 59 | 63 | 6 / 26 | 4 / 30 |
| 0.1 pp | 55 | 54 | 5 / 26 | 2 / 30 |
| 0.5 pp | 33 | 35 | 1 / 26 | 1 / 30 |
| 1.0 pp | 17 | 15 | 1 / 26 | 0 / 30 |

The stronger check aligns each multi-field group across all three folds. For each possible shared action, at least one fixed field must miss the tolerance in all folds. The witness can differ by action. At the 0.5-point tolerance just one group in each collection satisfied this criterion. The three folds have overlapping training data. Persistence is a sensitivity analysis, without independent replication of individual counterexamples. These results concern action selection under shared evidence. They do not imply that a richer model, better headers, additional candidates or serialized inspections cannot help.

## 6. Limitations and publication plan

The two studies share the same design team and the endpoints were examined before the additional analyses. The source registry, pretrained model familiarity, sampling cap, category cap and arbitrary header vocabulary all limit external validity. Much of the evidence concerns encoding. Health-related datasets are overrepresented in the follow-up. No clinical, financial or operational security use is supported. We do not know whether some variables were recorded after their outcomes. The application screens direct training-label copies and exact predictor duplication. Hidden subjects, post-outcome availability and indirect target leakage need independent review.

A credible next study would use a domain with known collection time or entity boundaries and an independently selected source list. Before measuring outcomes, agree on a practical benefit margin, what a summary costs, the full-information alternative and an endpoint hierarchy. Freeze acquisition rules, exclusions and the validation split. Ask two independent reviewers to assess task suitability and timing of features with the [outcome-blind materials](review/README.md). Report raw agreement and [Cohen’s kappa](https://journals.sagepub.com/doi/10.1177/001316446002000104) if defined. No human ratings are included. Obtain the department’s guidance on review and disclosure, and confirm data licenses for the intended publication.

The most defensible claim at this point concerns measurement. Descriptive evidence of distinguishability can be an artifact of finer input partitions. The two cost-matched scoring experiments did not demonstrate consistent predictive benefit. A novel method or an established improvement over stronger automated preparation systems would require further evidence.

### Materials and audit trail

- [OpenML sources](SOURCES.md), [UCI sources](UCI.md), [model revisions](../../src/aura_proto/lab/models.json), [additional family](../../src/aura_proto/lab/replication.json).
- [Public pilot](PILOT_PLAN.md), [additional family](REPLICATION.md), [pipeline replay](FOLLOW_UP.md), [diagnostics](DIAGNOSTICS.md), [selective action](SELECTIVE.md), [stopping](STOPPING.md), [catalogue flag](METADATA.md), [UCI follow-up](HOLDOUT.md).
- [Supervised search and symmetry](REFERENCES_PLAN.md), [sufficiency analysis](SUFFICIENCY_PLAN.md), [partition control](PARTITION_CONTROL.md), [oracle stability](ORACLE_STABILITY.md).
- [Replicate the numbers](REPRODUCE.md), [inspect records](../../results/README.md), [launch the project](../../README.md).

The team should verify the generated implementation and draft, replicate the study independently, and follow its institution’s and intended venue’s policies on AI-assisted work and authorship. Internal hashes protect against accidental changes. They do not constitute third-party registration or independent validation.
