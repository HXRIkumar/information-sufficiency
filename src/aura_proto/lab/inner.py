"""A supervised search with a separate training-only selection boundary.

Unlike AURA's decision model, this comparator sees features and training labels.
It is never used for deciding which summaries to release.
"""

from __future__ import annotations

import math
from statistics import fmean

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from aura_proto.lab.data import Table, digest, folds
from aura_proto.lab.evidence import ACTIONS, MODELS
from aura_proto.lab.scoring import Evaluator
from aura_proto.oracle.leakage import Fold


def train_table(table: Table, outer: Fold) -> Table:
    """Return a self-contained table with no references to held-out data."""
    if outer.all_indices != tuple(range(len(table.x))) or len(table.x) != len(table.y):
        raise ValueError("Invalid outer partition")
    idx = list(outer.train)
    return Table(
        table.source,
        table.x.iloc[idx].reset_index(drop=True).copy(),
        table.y[idx].copy(),
        table.categoricals,
        len(idx),
    )


def choose(task: str, means: dict[str, float]) -> str:
    if (
        task not in ACTIONS
        or set(means) != set(ACTIONS[task])
        or not all(0 <= v <= 1 for v in means.values())
    ):
        raise ValueError("Incomplete or invalid inner scores")
    best = max(means.values())
    return next(a for a in ACTIONS[task] if best - means[a] <= 1e-12)


def select(training: Table, tasks: list[tuple[str, str]], model: str) -> dict:
    """Score one change at a time inside a training set, then fix the joint plan."""
    if model not in MODELS or not tasks or len(dict(tasks)) != len(tasks):
        raise ValueError("Provide one valid task per nominated column")
    if any(
        c not in training.x
        or task not in ACTIONS
        or (task == "encoding") != (c in training.categoricals)
        for c, task in tasks
    ):
        raise ValueError("Incompatible column or preprocessing task")
    if min(np.unique(training.y, return_counts=True)[1]) < 3:
        raise ValueError("The supervised search needs three training rows per class.")
    totals = {c: {a: [] for a in ACTIONS[t]} for c, t in tasks}
    groups = pd.util.hash_pandas_object(training.x, index=False).to_numpy()
    seen, audit = [], []
    count = 0
    for part in folds(training.x, training.y, seed=8174):
        train, test = list(part.train), list(part.test)
        if np.intersect1d(groups[train], groups[test]).size:
            raise ValueError("Duplicate group in inner split")
        seen.extend(test)
        scorer = Evaluator(training, part)
        for c, t in tasks:
            for a, scores in totals[c].items():
                result = scorer.score(c, t, a, model)
                if result["n"] != len(test):
                    raise ValueError("Inner validation coverage changed")
                scores.append(result["balanced_accuracy"])
        count += scorer.fits
        audit.append(
            {
                "fold": part.index,
                "n_train": len(train),
                "n_test": len(test),
                "test_digest": digest(str(part.test)),
                "overlap": 0,
                "least_train": int(np.unique(training.y[train], return_counts=True)[1].min()),
                "least_test": int(np.unique(training.y[test], return_counts=True)[1].min()),
            }
        )
    if len(audit) != 3 or sorted(seen) != list(range(len(training.y))):
        raise ValueError("Incomplete inner evaluation")
    choices = []
    for c, t in tasks:
        means = {a: fmean(v) for a, v in totals[c].items()}
        action = choose(t, means)
        choices.append(
            {
                "column": c,
                "task": t,
                "action": action,
                "default": ACTIONS[t][0],
                "fold_scores": totals[c],
                "means": means,
            }
        )
    return {"choices": choices, "folds": audit, "inner_fits": count}


def compare(table: Table, outer: Fold, tasks: list[tuple[str, str]], model: str) -> dict:
    """Freeze actions before any access to the outer test for scoring."""
    with threadpool_limits(limits=1):
        fixed = select(train_table(table, outer), tasks, model)
        plan = {d["column"]: d["action"] for d in fixed["choices"]}
        evaluator = Evaluator(table, outer)
        default = evaluator.pipeline({}, model)
        pipeline = evaluator.pipeline(plan, model)
        scores = {c: evaluator.score(c, t, plan[c], model) for c, t in tasks}
    if any(
        s["n"] != len(outer.test) or not math.isfinite(s["balanced_accuracy"])
        for s in [default, pipeline, *scores.values()]
    ):
        raise ValueError("Incomplete outer evaluation")
    return {
        **fixed,
        "default": default,
        "pipeline": pipeline,
        "scores": scores,
        "outer_fits": evaluator.fits,
        "fold": outer.index,
        "model": model,
        "n_train": len(outer.train),
        "n_test": len(outer.test),
        "test_digest": digest(str(outer.test)),
    }
