"""Exploratory no-LLM baseline and CPU-only option for the local workbench.

Fit action values relative to a deterministic default using development source
scores only. Cross-fit the choices by source before learning where to inspect.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

from aura_proto.lab.agent import Choice
from aura_proto.lab.analysis import evaluate
from aura_proto.lab.evidence import ACTIONS, Request
from aura_proto.lab.selective import fit_screen


def _features(req: Request, profile: dict | None):
    f = {"model": req.model, "tag": req.tag, "pair": req.model + "/" + req.tag}
    if profile is not None:
        for key, value in profile.items():
            val = str(value) if isinstance(value, str) else float(value) / 100
            f[key] = val
            f[req.model + "_" + key] = val
    return f


@dataclass(frozen=True)
class Portable:
    weights: dict

    def ask(self, req: Request, profile: dict | None = None) -> Choice:
        slot = req.task + ("/schema" if profile is None else "/summary")
        if slot not in self.weights:
            return Choice(req.actions[0], (1 / 3, 1 / 3, 1 / 3), 0, 0, 0)
        head = self.weights[slot]
        predicted = np.array(head["base"], dtype=float)
        for name, value in _features(req, profile).items():
            if isinstance(value, str):
                name += "=" + value
                value = 1
            if name in head["effects"]:
                predicted += np.asarray(head["effects"][name]) * value
        # Descriptive softmax of percentage-point estimates, never a calibrated probability.
        raw = np.exp(predicted - np.max(predicted))
        scores = tuple((raw / raw.sum()).tolist())
        return Choice(req.actions[int(np.argmax(predicted))], scores, 0, 0, 0)


def fit_portable(rows: list[dict]) -> Portable:
    if not rows or any(row["partition"] != "development" for row in rows):
        raise ValueError("Expected only development observations")
    heads = {}
    for task, actions in ACTIONS.items():
        subset = [r for r in rows if r["task"] == task]
        if not subset:
            continue
        counts = Counter(r["group"] for r in subset)
        w = [len(subset) / len(counts) / counts[r["group"]] for r in subset]
        observed = np.array([[r["ba"][a] for a in actions] for r in subset])
        y = 100 * (observed - observed[:, 0:1])
        for view in ("schema", "summary"):
            vec = DictVectorizer(sparse=False)
            x = vec.fit_transform(
                [
                    _features(Request(**r["request"]), r["profile"] if view == "summary" else None)
                    for r in subset
                ]
            )
            reg = Ridge(alpha=10.0, solver="svd").fit(x, y, sample_weight=w)
            heads[task + "/" + view] = {
                "base": reg.intercept_.tolist(),
                "effects": dict(zip(vec.feature_names_, reg.coef_.T.tolist(), strict=True)),
            }
    return Portable(heads)


def portable_study(records: list[dict], scope: str) -> dict:
    subset = [r for r in records if scope == "extended" or r["task"] != "transform"]
    train = [r for r in subset if r["partition"] == "development"]
    if len({r["group"] for r in train}) < 3:
        raise ValueError("Cross-fitting requires at least three development groups")
    complete = fit_portable(train)
    crossfit = {
        g: fit_portable([r for r in train if r["group"] != g])
        for g in sorted({r["group"] for r in train})
    }
    rows = []
    for row in subset:
        model = crossfit[row["group"]] if row["partition"] == "development" else complete
        req = Request(**row["request"])
        rows.append(
            {
                **row,
                "schema": asdict(model.ask(req)),
                "summary": asdict(model.ask(req, row["profile"])),
            }
        )
    study = evaluate(rows, scope)
    study["screen"] = fit_screen([r for r in rows if r["partition"] == "development"])
    study["weights"] = complete.weights
    return study
