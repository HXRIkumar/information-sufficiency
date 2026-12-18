# AURA public pilot • 18 December 2026

This is an exploratory engineering plan written before the new experiments. It is an internal record, not an externally registered protocol. It extends the project without amending the historical July findings. No paid calls, private data or cloud inference. The agent is a local constrained choice model. Do not use these benchmarks to make decisions about people.

## Question

When access to training data summaries is limited, can a model predict how much a second, summary-informed LLM choice will improve a preprocessing decision? Compare the actual chosen actions, with the downstream classifier held fixed. A negative or negligible effect is a valid result.

## Populations and units

- Use catalog.json, fixed before scoring. Development and evaluation never share a registered source group. The earlier Car, Tic-tac-toe and Credit Approval checks stay on development. Cleveland and Hungarian heart share one evaluation group. Other semantic overlap, prior LLM familiarity and hidden entity links cannot be ruled out. Domain and size are heterogeneous. These data include real observations, games and derived benchmark tables.
- Sample at most 3,000 rows uniformly before splitting (seed 8173). Cap six columns per decision task using a deterministic hash order. Use the ARFF declarations and a fixed list of imputation requests based on public metadata. This conditions on a known preprocessing task. Discovering dirty fields is a separate cost. No per-case profiling for the router.
- Three stratified outer folds, with identical feature rows kept together. Training and test rows are disjoint, preserving class coverage. The fold assignment can use labels. No target values are available to the decision model or its summary. A single intervention changes one column at a time. Keep the other columns fixed. Always evaluate all held-out rows. No claim of external temporal validation.
- Categorical choices are one-hot with category cap 32, sorted ordinal and training frequency. Numeric imputation choices are median, mean and median with missing indicator. Numeric transformation is an additional exploratory task (standardization, signed log and Gaussian quantile transform). Transform inputs get training median fill. Numeric outputs are standardized from training only. No target encoding or deletion of rows. Class-balanced logistic regression and class-balanced histogram gradient boosting (60 rounds, up to 15 leaves, no early stopping) are scored separately. Default is the first action in each list.

## Evidence and cost

- Use fixed four-bit MLX model revisions. Primary local agent is Qwen3-4B-Instruct-2507. Qwen3-0.6B is a size sensitivity comparison within the same family. A schema request includes task, classifier and a closed-list header tag. No free-form source text, identifiers, raw cells or labels. For the richer view add only coarse summaries of the named training feature. No code generation. No raw values in model logs. The scoring pipeline itself must still process local rows.
- Score only the three single-token option labels after a fixed chat template with reasoning disabled. Rotate each action through each position. Use the average of the three aligned softmax distributions. Break exact action ties by the published default order. Choice confidence is the largest mean restricted probability. It is not verbalized confidence and it may be badly calibrated.
- Evaluate all views offline for the paired study. Separately log actual computations and the calls and input tokens a policy would require without memoization. One inspection costs one additional summary with three option orders. Count is primary. Token and local runtime may differ. No paid API or token pricing assumed.

## Prediction and evaluation

- Fit a ridge regressor (penalty 10) per agent predicting the held-out balanced accuracy difference in percentage points, using only schema-side signals. Include task, downstream model, semantic tag, selected action, interactions of task and model, choice probabilities and order agreement. Give each development group equal total weight. No tuning on evaluation outcomes.
- At 25% capacity, inspect floor(N/4) decisions per dataset, model and fold (N is the number of requested columns). Rank by predicted gain. Deterministic independent hash tie breaking within batches. Primary comparison is against the exact expectation for uniform random selection at identical capacity. Also compare lowest confidence, task and model alone, schema only, always inspect, fixed non-LLM defaults and a simple profile rule. Hindsight is the optimistic result from sorting the realized gains at that budget. It is unavailable to the router.
- Report paired differences per evaluation source group, equal-weighted across groups with the two classifiers averaged within each source. Include the two classifiers separately. Report percentile intervals from 10,000 resamples of entire evaluation groups with a fixed policy, raw per-group values, actual inspections, improvements, losses and ties. Primary analysis includes encoding and imputation when available. Report a separate broader analysis including transformation. Report 0/10/25/50/100% budgets and macro-F1 sensitivity. No significance or equivalence claims from these small pilot groups.
- Additional diagnostics may include probability calibration relative to a stated empirical tolerance, mirrored header tests, coverage curves, a composed pipeline and prospective execution. Mark them exploratory. Never deploy a learned rule solely because it wins a post-hoc subgroup. Reserve fresh, independently chosen data for future confirmation.
- Integrity policy: fail closed on modified files or unsupported options. A numerical or structural failure stops the run for investigation. Log changes and restart affected runs. Never silently drop hard cases.

## Decisions still open

Have the guide approve the primary domain, target effect, candidate registry, release restrictions, access policy, TRL rubric and confirmatory budget. The pilot does not attest formal ratification or a completed review.
