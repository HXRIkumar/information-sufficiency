"""Matched, single-column interventions. An evaluation never excludes a test row."""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, f1_score
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, QuantileTransformer, StandardScaler

from aura_proto.lab.data import DEFAULT_SEED, Table
from aura_proto.lab.evidence import ACTIONS, MODELS
from aura_proto.oracle.leakage import Fold


def encode(column: pd.Series, fold: Fold, action: str) -> tuple[np.ndarray, np.ndarray]:
    """Fit the candidate on the training portion and apply it to both portions."""
    training = column.iloc[list(fold.train)]
    testing = column.iloc[list(fold.test)]
    if action in ACTIONS["encoding"]:
        # Distinguish missing from literal strings such as 'missing' and 'NA'.
        def codes(part):
            return np.asarray(["?" if pd.isna(v) else ":" + str(v) for v in part], dtype=object)

        tr, te = codes(training), codes(testing)
        if action == "frequency":
            mapping = pd.Series(tr).value_counts(normalize=True).to_dict()
            return _scale(
                *[np.array([mapping.get(v, 0.0) for v in values])[:, None] for values in (tr, te)]
            )
        if action == "one_hot":
            encoder = OneHotEncoder(handle_unknown="ignore", max_categories=32, sparse_output=False)
            encoder.fit(tr[:, None])
            return encoder.transform(tr[:, None]), encoder.transform(te[:, None])
        ordered = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        ordered.fit(tr[:, None])
        return _scale(ordered.transform(tr[:, None]), ordered.transform(te[:, None]))
    if action not in ACTIONS["imputation"] + ACTIONS["transform"]:
        raise ValueError("Unknown numeric transformation")
    train = training.to_numpy(dtype=float, na_value=np.nan)
    test = testing.to_numpy(dtype=float, na_value=np.nan)
    if np.isinf(train).any() or np.isinf(test).any():
        raise ValueError("Infinite inputs are unsupported")
    valid = train[~np.isnan(train)]
    fill = (np.mean(valid) if action == "mean" else np.median(valid)) if len(valid) else 0.0
    u, v = (np.where(np.isnan(values), fill, values).reshape(-1, 1) for values in (train, test))
    if action == "rank":
        transformer = QuantileTransformer(
            n_quantiles=min(100, len(u)),
            output_distribution="normal",
            random_state=DEFAULT_SEED,
            subsample=None,
        ).fit(u)
        u, v = transformer.transform(u), transformer.transform(v)
    elif action == "signed_log":
        u, v = (np.sign(z) * np.log1p(np.abs(z)) for z in (u, v))
    a, b = _scale(u, v)
    if action == "indicator":
        return np.column_stack((a, np.isnan(train))), np.column_stack((b, np.isnan(test)))
    return a, b


def _scale(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    scale = StandardScaler().fit(a)
    return scale.transform(a), scale.transform(b)


@dataclass
class Evaluator:
    table: Table
    fold: Fold
    seed: int = DEFAULT_SEED
    _blocks: dict = field(default_factory=dict, init=False, repr=False)
    _cache: dict = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self):
        if self.fold.all_indices != tuple(range(len(self.table.x))):
            raise ValueError("Fold must contain the full population exactly once")

    def _block(self, col: str, action: str):
        key = (col, action)
        if key not in self._blocks:
            self._blocks[key] = encode(self.table.x[col], self.fold, action)
        return self._blocks[key]

    def score(self, column: str, task: str, action: str, model: str) -> dict:
        if task not in ACTIONS or action not in ACTIONS[task] or column not in self.table.x:
            raise ValueError("Action is not allowed for this task")
        if (task == "encoding") != (column in self.table.categoricals):
            raise ValueError("Action does not match the column type")
        return self.pipeline({column: action}, model)

    def pipeline(self, overrides: dict[str, str], model: str) -> dict:
        """Also supports a composed pipeline, which must be evaluated separately."""
        if model not in MODELS or set(overrides) - set(self.table.x):
            raise ValueError("Unknown model or column")
        plan = {}
        for col in self.table.x:
            cat = col in self.table.categoricals
            action = overrides.get(col, "one_hot" if cat else "median")
            if cat != (action in ACTIONS["encoding"]):
                raise ValueError("Action and column kind do not match")
            # Standard on a complete column and median use the same reference transform.
            plan[col] = "median" if action == "standard" else action
        key = (model, tuple(plan.values()))
        if key not in self._cache:
            columns = [self._block(c, a) for c, a in plan.items()]
            train, test = (np.hstack([b[i] for b in columns]) for i in (0, 1))
            y_train, y_test = (
                self.table.y[list(rows)] for rows in (self.fold.train, self.fold.test)
            )
            if model == "lr":
                clf = LogisticRegression(
                    class_weight="balanced", max_iter=1500, random_state=self.seed
                )
            else:
                clf = HistGradientBoostingClassifier(
                    class_weight="balanced",
                    max_iter=60,
                    max_leaf_nodes=15,
                    random_state=self.seed,
                    early_stopping=False,
                )
            with warnings.catch_warnings():
                warnings.simplefilter("error", ConvergenceWarning)
                pred = clf.fit(train, y_train).predict(test)
            if len(pred) != len(self.fold.test):
                raise RuntimeError("Candidate changed the evaluation population")
            self._cache[key] = {
                "n": len(pred),
                "balanced_accuracy": float(balanced_accuracy_score(y_test, pred)),
                "macro_f1": float(f1_score(y_test, pred, average="macro", zero_division=0)),
            }
        return self._cache[key].copy()

    @property
    def fits(self):
        return len(self._cache)
