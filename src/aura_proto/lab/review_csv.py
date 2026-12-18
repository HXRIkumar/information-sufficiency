"""Local CSV checks are separate from the frozen decision model and evidence budget."""

from __future__ import annotations

import csv
import io

import numpy as np
import pandas as pd

from aura_proto.lab.runtime import prepare_csv


def input_review(raw: str, target: str, tasks: dict) -> dict:
    """Block direct one-to-one recodings learned from the training partition only.

    Only column positions are included in the error. A perfectly predictive
    training field can be legitimate, so potential proxies merit human review.
    """
    table, fold, _, _ = prepare_csv(raw, target, tasks)
    tr, te = list(fold.train), list(fold.test)
    labels = table.y[tr]
    num = len(set(labels))
    for name in table.x:
        codes, levels = pd.factorize(table.x[name].iloc[tr], use_na_sentinel=False)
        if len(levels) == num and len(set(zip(codes, labels, strict=True))) == num:
            cols = next(csv.reader(io.StringIO(raw.lstrip("\ufeff"), newline="")))
            idx = [s.strip() for s in cols].index(name) + 1
            raise ValueError(
                f"Possible target copy in CSV column {idx}. Its training values map one-to-one "
                "to the labels. Check its origin and exclude it from this evaluation."
            )
    groups = pd.util.hash_pandas_object(table.x, index=False).to_numpy()
    overlap = len(np.intersect1d(groups[tr], groups[te]))
    if overlap:
        raise ValueError("Equivalent rows cross the split. Check identifiers and duplicates.")
    return {
        "classes": num,
        "least_train": int(np.bincount(labels).min()),
        "least_test": int(np.bincount(table.y[te]).min()),
        "duplicates": int(table.x.duplicated().sum()),
        "overlap": overlap,
        "one_to_one_training_proxies": 0,
        "training_rows": len(tr),
        "test_rows": len(te),
    }


def add_supervised(output: dict, raw: str, target: str, tasks: dict) -> None:
    """Independently search on labeled training rows after the router has acted."""
    from aura_proto.lab.inner import compare

    table, fold, fields, _ = prepare_csv(raw, target, tasks)
    comparison = compare(table, fold, fields, output["model"])
    if output["default"] != comparison["default"] or output["n_test"] != comparison["n_test"]:
        raise ValueError("Supervised and restricted comparisons used different splits")
    output["supervised"] = comparison["pipeline"]
    output["inner_audit"] = {
        k: comparison[k] for k in ("folds", "inner_fits", "outer_fits", "test_digest")
    }
    for r, d in zip(output["decisions"], comparison["choices"], strict=True):
        if (r["column"], r["task"]) != (d["column"], d["task"]):
            raise ValueError("Supervised decisions use different fields")
        r["inner"] = {k: d[k] for k in ("action", "means", "fold_scores")}
