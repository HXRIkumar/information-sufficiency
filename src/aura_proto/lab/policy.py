"""Learning and budgeting see no profiles, target vectors or individual model scores."""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeVar

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

from aura_proto.lab.agent import Choice
from aura_proto.lab.evidence import Request

T = TypeVar("T")


@dataclass(frozen=True)
class Context:
    # A join handle used only to route decisions and break ties, never as a feature.
    handle: str
    request: Request
    prior: Choice

    def features(self, variant: str = "gain") -> dict[str, str | float]:
        r = self.request
        feat: dict[str, str | float] = {
            "task": r.task,
            "downstream": r.model,
            "interaction": r.task + "/" + r.model,
        }
        if variant == "task":
            return feat
        feat.update(tag=r.tag, action=self.prior.action)
        if variant == "gain":
            feat.update(
                {
                    f"p_{name}": prob
                    for name, prob in zip(r.actions, self.prior.probabilities, strict=True)
                }
            )
            feat["agreement"] = self.prior.agreement
        return feat


@dataclass(frozen=True)
class Example:
    context: Context
    group: str
    partition: str
    gain_pp: float


@dataclass(frozen=True)
class GainPolicy:
    """Portable linear model. The stored coefficients are plain numbers, never pickles."""

    intercept: float
    coefficients: dict[str, float]
    training_groups: tuple[str, ...]
    variant: str

    @classmethod
    def fit(cls, examples: Sequence[Example], variant: str = "gain") -> GainPolicy:
        if variant not in {"gain", "task", "no_confidence"}:
            raise ValueError("Unknown router variant")
        if not examples or any(e.partition != "development" for e in examples):
            raise ValueError("Training must use development examples only")
        counts = Counter(e.group for e in examples)
        if len(counts) < 2:
            raise ValueError("At least two development sources required")
        v = DictVectorizer(sparse=False)
        x = v.fit_transform([e.context.features(variant) for e in examples])
        y = np.asarray([e.gain_pp for e in examples])
        weights = np.asarray([len(examples) / len(counts) / counts[e.group] for e in examples])
        reg = Ridge(alpha=10.0, solver="svd").fit(x, y, sample_weight=weights)
        coefs = dict(zip(v.feature_names_, map(float, reg.coef_), strict=True))
        return cls(float(reg.intercept_), coefs, tuple(sorted(counts)), variant)

    def predict(self, cases: Sequence[Context]) -> list[float]:
        def score(item: Context) -> float:
            result = self.intercept
            for key, value in item.features(self.variant).items():
                if isinstance(value, str):
                    result += self.coefficients.get(key + "=" + value, 0)
                else:
                    result += self.coefficients.get(key, 0) * value
            return result

        return [score(item) for item in cases]


def priority_order(cases: Sequence[Context], scores: Sequence[float]) -> list[int]:
    def priority(i: int):
        tie = hashlib.sha256(("aura-tie-8173:" + cases[i].handle).encode()).digest()
        return -scores[i], tie

    return sorted(range(len(cases)), key=priority)


def select(cases: Sequence[Context], scores: Sequence[float], budget: float) -> set[str]:
    if not 0 <= budget <= 1 or len(cases) != len(scores) or not all(map(math.isfinite, scores)):
        raise ValueError("Supply one finite score per case and a budget between 0 and 1")
    if len({c.handle for c in cases}) != len(cases):
        raise ValueError("Duplicate case ID")

    first = priority_order(cases, scores)[: math.floor(len(cases) * budget)]
    return {cases[i].handle for i in first}


class DecisionSession:
    """A one-shot permit per selected feature. Failed requests consume their permit."""

    def __init__(
        self,
        cases: Sequence[Context],
        scores: Sequence[float],
        budget: float,
        positive_only: bool = False,
    ):
        chosen = select(cases, scores, budget)
        if positive_only:
            chosen &= {case.handle for case, score in zip(cases, scores, strict=True) if score > 0}
        self._selected = frozenset(chosen)
        self._used: set[str] = set()

    @property
    def selected(self) -> frozenset[str]:
        return self._selected

    def inspect(self, handle: str, release: Callable[[], T]) -> T:
        if handle not in self._selected or handle in self._used:
            raise PermissionError("No unused permit for this column")
        self._used.add(handle)
        return release()

    @property
    def remaining(self) -> int:
        return len(self._selected) - len(self._used)
