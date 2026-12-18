**STATUS: RATIFIED (2026-06-27) by the lead.**

# OD-1 Linear-Family (L2-LR) Preprocessing Harness — provisional definition

Governed by Research Decision **OD-1** (`docs/decisions/OD-1.md`), D1. This file
defines the fixed, declared, out-of-scope preprocessing harness inside which the
secondary (linear) downstream family runs, and argues — decision-type by
decision-type — that it never overlaps or pre-empts the decision under test.

## 1. What the harness is

The secondary family is **L2-regularized Logistic Regression**:
`LogisticRegression(penalty="l2", C=1.0, solver="lbfgs", max_iter=1000, random_state=seed)`.

It consumes **exactly the same per-fold feature matrix that the primary family
(HistGradientBoosting) consumes** — the matrix produced by the already-frozen
reference pipeline in `oracle/pipeline.py::assemble_fold`. That matrix is built,
per fold, as:

- **Studied feature (the decision under test):** the *candidate decision* transform
  is applied to the feature under test (e.g. for an `encoding` instance the
  candidate supplies `one_hot`/`ordinal`/`target`/`frequency`/`leave_as_numeric`).
  The harness does **not** touch this block.
- **Every OTHER (non-target) column — this is the harness:** a fixed encoding+scaling
  step, identical across all candidate decisions for the instance:
  - numeric column (storage int/float, not logically categorical) →
    train-mean imputation + `StandardScaler` (fit on the train fold only);
  - categorical column (logical categorical or non-numeric dtype) →
    `OneHotEncoder(handle_unknown="ignore")` (fit on the train fold only).
- **Target** column is excluded from features.

Runnable pseudocode (the harness = the non-test branch already in `assemble_fold`):

```python
# per fold, via LeakageGuard.fit_apply on the TRAIN view only:
blocks = [candidate_transform.fit_apply(studied_feature)]          # decision under test — NOT harness
for col in dataset.columns:
    if col in (studied_feature, target):
        continue
    if is_numeric(col):                      # HARNESS
        blocks.append(StandardScaler().fit(train[col]).transform(col))   # train-mean imputed first
    else:                                    # HARNESS
        blocks.append(OneHotEncoder(handle_unknown="ignore").fit(train[col]).transform(col))
X = hstack(blocks)
# primary family:   HistGradientBoosting().fit(X_train, y_train)
# secondary family: LogisticRegression(penalty="l2", C=1.0, max_iter=1000).fit(X_train, y_train)
```

Both families train on the **same** `X`. For HistGB the harness scaling is a no-op
(trees are scale-invariant); for LR it is the necessary, declared preprocessing.

**The studied-feature block is deliberately NOT scaled/encoded by the harness.** Its
representation is whatever the candidate decision produces. This is what lets the
linear family be *sensitive to the decision under test* (a scale-/encoding-sensitive
family is the entire point of adding it) without the harness pre-empting that decision.

## 2. Why this does not contaminate the decision under test (per decision_type)

The guarantee is **structural**, not by convention: `assemble_fold` skips the studied
feature in its harness loop (`if spec.name in (feature, target): continue`), so the
harness provably never reads or rewrites the feature under test.

- **`transform`** (e.g. none/standardize/min_max/log/power/quantile): the harness must
  not scale the feature under test, or `none + harness-StandardScaler ≈ standardize`
  would pre-empt the decision. It does not: scaling is applied only to *other* numeric
  columns; the studied feature keeps the candidate's transform verbatim. LR therefore
  genuinely distinguishes `none` (raw) from `standardize`/`log`/… — the decision is
  observed, not erased.
- **`encoding`** (one_hot/ordinal/target/frequency/leave_as_numeric): the candidate
  supplies the studied feature's encoding; the harness one-hot-encodes only *other*
  categorical columns. It never re-encodes the feature under test. LR distinguishes
  `one_hot` (proper indicators) from `leave_as_numeric` (a single linear code term) —
  the H3-relevant divergence — because the candidate, not the harness, set that encoding.
- **`imputation`** (mean/median/mode/constant_sentinel/model_based/drop_rows/drop_column):
  the candidate fills/handles the studied feature's missingness; the harness mean-imputes
  only *other* columns' missing values (a fixed default that is never the decision under
  test). No overlap.
- **`outlier`** (keep/winsorize/remove_rows/transform): the candidate handles outliers in
  the studied feature; the harness applies no outlier handling to anything and never
  touches the studied block. No overlap.
- **`type_inference`** (numeric/categorical/datetime/boolean/drop): the candidate sets the
  studied feature's type treatment; the harness treats only *other* columns per their
  declared types. No overlap.

No decision_type required a harness that overlaps the decision under test, so no STOP
was triggered.

## 3. Recorded in provenance (part of 𝔇)

Recorded via `OracleConfig.fingerprint()` (already in the cache key and oracle-record
provenance): the downstream family set (`hist_gradient_boosting` primary,
`logistic_regression` secondary), the correctness metric (`balanced_accuracy`), and —
implicitly via the frozen `oracle/pipeline.py` code version — the harness identity:
"reference_pipeline: per-non-test-column StandardScaler(numeric) / OneHotEncoder(categorical),
train-fold-fit; studied feature untouched by the harness." Code version is part of the
cache key, so a harness change yields a new key (no silent reuse).

## 4. Alternatives considered and rejected

- **Additionally scale the studied-feature block for LR.** Rejected: for a `transform`
  instance this makes `none ≈ standardize`, contaminating the decision under test (the
  hard contamination rule). Keeping the studied block untouched is uniform across all
  decision types and contamination-free by construction.
- **Distance-based linear-ish learner (k-NN, RBF-SVM) instead of LR.** Rejected per OD-1
  §scientific-justification: distance models are sensitive to all preprocessing at once
  (diffuse, non-attributable) and add hyperparameter fragility; L2-LR's sensitivities map
  cleanly onto the transform/encoding decisions.
- **Per-family metric pairing (HistGB+balanced-accuracy, LR+macro-F1).** Rejected for the
  per-family correctness / determinacy classification: pairing a different metric with each
  family would conflate *metric* dependence with *model-class* dependence. We therefore use
  the **primary metric (balanced accuracy) for both families' correctness**, so a
  "model-dependent" classification is genuinely model-class-dependent. macro-F1 remains the
  declared secondary metric (D1) for future sensitivity reporting; per-family macro-F1
  reporting is deferred (not gating). **Flagged for ratification.**
- **One determinacy edge case.** OD-1 D3 defines "model-dependent" as "both families
  determinate but acceptable sets differ." The empirically central case (the `transform`
  cell: indeterminate under HistGB, determinate under LR) is "exactly one family
  determinate," which D3's three iff-clauses do not literally name. We classify it as
  **model-dependent** (the families diverge on determinacy), matching OD-1 STEP-8's stated
  expectation and D3's intent that "family divergence is a reported outcome." Recorded in
  `docs/implementation_decisions.md` and `docs/questions.md` (Q-OD-1) for ratification.
