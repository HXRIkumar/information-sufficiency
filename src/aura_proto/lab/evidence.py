"""The only information released to the lab decision model.

Source identifiers, free text and target values never enter this interface.
Profiles are coarse descriptive evidence, not a differential privacy mechanism.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

ACTIONS = {
    "encoding": ("one_hot", "ordinal", "frequency"),
    "imputation": ("median", "mean", "indicator"),
    "transform": ("standard", "signed_log", "rank"),
}
MODELS = ("lr", "hgb")
TAGS = {
    "code": {"id", "code", "zip", "region", "state", "area", "country", "city", "district"},
    "ordered": {"level", "severity", "size", "grade", "rank", "rating", "education", "stage"},
    "binary": {"is", "has", "flag", "yes", "no", "indicator", "measured"},
    "time": {"day", "month", "age", "time", "duration", "year", "date", "period", "hour"},
    "amount": {"price", "income", "cost", "balance", "amount", "gain", "loss", "capital"},
    "count": {"total", "count", "number", "freq", "num", "times"},
    "kind": {"type", "class", "job", "workclass", "occupation", "category", "group", "status"},
}


@dataclass(frozen=True)
class Request:
    task: str
    model: str
    tag: str

    def __post_init__(self):
        if self.task not in ACTIONS or self.model not in MODELS:
            raise ValueError("Unrecognized preprocessing request")
        if self.tag not in (*TAGS, "unknown"):
            raise ValueError("A header may only supply an allowlisted semantic tag")

    @classmethod
    def from_header(cls, header: str, task: str, model: str) -> Request:
        words = set(re.findall("[a-z]+", header.lower()))
        tag = next((tag for tag, terms in TAGS.items() if words & terms), "unknown")
        return cls(task, model, tag)

    def payload(self) -> dict[str, str]:
        return asdict(self)

    @property
    def actions(self) -> tuple[str, ...]:
        return ACTIONS[self.task]


def _pct(fraction: float) -> int:
    return int(round(20 * fraction)) * 5


def describe(request: Request, training_feature: pd.Series) -> dict[str, int | str]:
    """Caller passes only the selected training column. No rows or category labels leave."""
    if len(training_feature) < 20:
        raise ValueError("At least 20 training rows are required to release a summary")
    present = training_feature.dropna()
    n = len(present)
    result: dict[str, int | str] = {"missing_pct": _pct(1 - n / len(training_feature))}
    if n < 10:
        return {"status": "insufficient_observations"}
    if request.task == "encoding":
        counts = present.value_counts()
        counts = counts[counts > 0]
        k = len(counts)
        result["distinct_band"] = next(
            label
            for bound, label in [
                (1, "1"),
                (2, "2"),
                (8, "3-8"),
                (32, "9-32"),
                (128, "33-128"),
                (n, "129+"),
            ]
            if k <= bound
        )
        result["largest_group_pct"] = _pct(counts.max() / n)
        result["rare_group_mass_pct"] = _pct(counts[counts < 5].sum() / n)
        return result
    values = present.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite numeric values")
    q1, q2, q3 = np.quantile(values, [0.25, 0.5, 0.75])
    iqr = q3 - q1
    skew = (q3 - 2 * q2 + q1) / iqr if iqr else 0
    result["shape"] = "right" if skew > 0.25 else "left" if skew < -0.25 else "central"
    result["outlier_pct"] = _pct(np.mean((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)))
    result["zero_pct"] = _pct(np.mean(values == 0))
    return result
