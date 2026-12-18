"""Closed-choice local model. This module has no access to the downstream scorer."""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from aura_proto.lab.evidence import Request

DESCRIPTIONS = {
    "one_hot": "one-hot encode (pool the tail at 32 output columns)",
    "ordinal": "sorted ordinal codes, then standardize",
    "frequency": "training-category frequencies, then standardize",
    "median": "training median then standardize",
    "mean": "training mean then standardize",
    "indicator": "median and standardize, plus a missingness flag",
    "standard": "standardize the numeric feature",
    "signed_log": "signed log(1 + absolute value), then standardize",
    "rank": "map training quantiles to a normal distribution and standardize",
}
MODEL_NAMES = {"lr": "L2 logistic regression", "hgb": "histogram gradient boosting trees"}
_DISTINCT = ("1", "2", "3-8", "9-32", "33-128", "129+")


@dataclass(frozen=True)
class Choice:
    action: str
    probabilities: tuple[float, ...]
    agreement: float
    calls: int
    tokens: int

    @property
    def confidence(self) -> float:
        return max(self.probabilities)


class Voter(Protocol):
    name: str

    def vote(self, prompt: str) -> tuple[list[float], int]: ...


def _validate(profile: dict, task: str):
    if profile == {"status": "insufficient_observations"}:
        return
    if task == "encoding":
        keys = {"missing_pct", "distinct_band", "largest_group_pct", "rare_group_mass_pct"}
        if profile.get("distinct_band") not in _DISTINCT:
            raise ValueError("Invalid distinct band")
    else:
        keys = {"missing_pct", "shape", "outlier_pct", "zero_pct"}
        if profile.get("shape") not in ("left", "central", "right"):
            raise ValueError("Invalid shape band")
    if set(profile) != keys:
        raise ValueError("Only predefined summary fields are permitted")
    for k, v in profile.items():
        if k.endswith("_pct") and (type(v) is not int or v not in range(0, 101, 5)):
            raise ValueError("Only rounded percentages are permitted")


def render(req: Request, profile: dict | None, rotation: int) -> str:
    if profile is not None:
        _validate(profile, req.task)
    options = req.actions[rotation:] + req.actions[:rotation]
    menu = "\n".join(
        f"{letter}. {DESCRIPTIONS[action]}" for letter, action in zip("ABC", options, strict=True)
    )
    evidence = "unavailable" if profile is None else json.dumps(profile, sort_keys=True)
    kind = "nominal categorical" if req.task == "encoding" else "numeric"
    return (
        "Choose one preprocessing step for one column in a tabular classification task. "
        "Maximize balanced accuracy on unseen rows. The classifier uses balanced class weights. "
        "Other columns are preprocessed separately. The header hint can be unreliable. "
        "Percentages are rounded to the nearest 5 percentage points.\n"
        f"Classifier: {MODEL_NAMES[req.model]}\nTask: {req.task}\n"
        f"Data type: {kind}\nHeader hint: {req.tag}\nTraining summary: {evidence}\n"
        f"{menu}\nReply with just the single letter of the best option (A, B, or C)."
    )


def decide(voter: Voter, req: Request, profile: dict | None = None) -> Choice:
    aligned = []
    tokens = 0
    for k in range(3):
        probs, n = voter.vote(render(req, profile, k))
        if len(probs) != 3 or not math.isclose(sum(probs), 1, abs_tol=1e-6) or min(probs) < 0:
            raise ValueError("Invalid choice probabilities")
        aligned.append(np.roll(probs, k))
        tokens += n
    avg = np.mean(aligned, axis=0)
    best = int(np.argmax(np.round(avg, 12)))
    agreement = np.mean(np.argmax(aligned, axis=1) == best)
    return Choice(req.actions[best], tuple(float(f) for f in avg), float(agreement), 3, tokens)


def models():
    return json.loads(Path(__file__).with_name("models.json").read_text(encoding="utf-8"))


def verify_model(folder: Path, key: str) -> None:
    for name, values in models()[key]["files"].items():
        path = folder / name
        if not path.is_file() or path.stat().st_size != values["size"]:
            raise ValueError(f"Missing or incomplete {name}. Run aura model {key}.")
        if values["sha256"]:
            with path.open("rb") as f:
                good = hashlib.file_digest(f, "sha256").hexdigest() == values["sha256"]
        else:
            prefix = f"blob {values['size']}\0".encode()
            good = hashlib.sha1(prefix + path.read_bytes()).hexdigest() == values["git_blob"]
        if not good:
            raise ValueError(f"Model file checksum mismatch for {name}")


class LocalVoter:
    """Scores next-token logits without generating or executing arbitrary text."""

    def __init__(self, key: str, root: Path, cache: Path):
        spec = models()[key]
        self.name = key
        self.folder = root / spec["id"].split("/")[-1]
        verify_model(self.folder, key)
        import mlx.core as mx
        from mlx_lm import load

        self.mx = mx
        self.model, self.tokenizer = load(str(self.folder))
        options = [self.tokenizer.encode(a, add_special_tokens=False) for a in "ABC"]
        if any(len(ids) != 1 for ids in options):
            raise ValueError("Each option must be exactly one token")
        self.indices = mx.array([ids[0] for ids in options])
        self.revision = spec["revision"]
        self.computed = 0
        self.cache_hits = 0
        self.input_tokens = 0
        self.seconds = 0.0
        cache.parent.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(cache)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS votes "
            "(id TEXT PRIMARY KEY, answer TEXT, tokens INTEGER, seconds REAL)"
        )

    def close(self):
        self.db.close()

    def vote(self, prompt: str) -> tuple[list[float], int]:
        mx = self.mx
        ids = self.tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        key = hashlib.sha256(json.dumps([self.revision, ids, "ABC-v1"]).encode()).hexdigest()
        row = self.db.execute("SELECT answer,tokens FROM votes WHERE id=?", (key,)).fetchone()
        if row:
            self.cache_hits += 1
            return json.loads(row[0]), int(row[1])
        now = time.monotonic()
        logits = self.model(mx.array([ids]))[0, -1, self.indices].astype(mx.float32)
        probs = mx.softmax(logits).tolist()
        elapsed = time.monotonic() - now
        self.db.execute(
            "INSERT OR REPLACE INTO votes VALUES(?,?,?,?)",
            (key, json.dumps(probs, allow_nan=False), len(ids), elapsed),
        )
        self.db.commit()
        self.computed += 1
        self.input_tokens += len(ids)
        self.seconds += elapsed
        return probs, len(ids)
