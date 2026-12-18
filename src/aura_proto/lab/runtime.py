"""Prospective local execution. Only inspected columns pass through describe()."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from aura_proto.lab.agent import Choice, Voter, decide
from aura_proto.lab.data import Source, Table, folds
from aura_proto.lab.evidence import ACTIONS, Request, describe
from aura_proto.lab.policy import Context, DecisionSession, GainPolicy
from aura_proto.lab.scoring import Evaluator
from aura_proto.lab.selective import screen

MAX_BYTES = 4_000_000
MAX_ROWS = 3000
MAX_COLS = 40


class DecisionModel(Protocol):
    def ask(self, req: Request, profile: dict | None = None) -> Choice: ...


@dataclass(frozen=True)
class LLM:
    voter: Voter

    def ask(self, req: Request, profile: dict | None = None) -> Choice:
        return decide(self.voter, req, profile)


def execute(
    tasks: list[tuple[str, str]],
    model: str,
    budget: float,
    policy: GainPolicy,
    agent: DecisionModel,
    get_training: Callable[[str], pd.Series],
    handles: dict[str, str] | None = None,
    positive_only: bool = False,
) -> dict:
    """Make initial decisions first. Only permitted closures can read selected training data."""
    if not tasks or len({c for c, _ in tasks}) != len(tasks) or not 0 <= budget <= 1:
        raise ValueError("Select distinct columns and a valid inspection budget")
    contexts = []
    for pos, (name, kind) in enumerate(tasks):
        req = Request.from_header(name, kind, model)
        handle = handles[name] if handles is not None else str(pos)
        contexts.append(Context(handle, req, agent.ask(req)))
    estimates = policy.predict(contexts)
    session = DecisionSession(contexts, estimates, budget, positive_only)
    results = []
    total_calls = total_tokens = 0
    for (name, _), ctx, gain in zip(tasks, contexts, estimates, strict=True):
        start = ctx.prior
        summary = None
        end = start
        total_calls += start.calls
        total_tokens += start.tokens
        if ctx.handle in session.selected:
            summary = session.inspect(
                ctx.handle, lambda c=name, r=ctx.request: describe(r, get_training(c))
            )
            end = agent.ask(ctx.request, summary)
            total_calls += end.calls
            total_tokens += end.tokens
        if end.action not in ctx.request.actions:
            raise ValueError("Invalid output. No transformations executed.")
        results.append(
            {
                "column": name,
                "tag": ctx.request.tag,
                "task": ctx.request.task,
                "before": start.action,
                "after": end.action,
                "profile": summary,
                "estimated_gain_pp": gain,
                "inspected": summary is not None,
            }
        )
    if session.remaining:
        raise RuntimeError("Some inspection permits were not consumed")
    return {
        "decisions": results,
        "inspections": len(session.selected),
        "calls": total_calls,
        "input_tokens": total_tokens,
        "raw_cells_in_prompts": 0,
        "budget": budget,
        "capacity": int(len(tasks) * budget),
        "positive_only": positive_only,
        "model": model,
    }


def _read_csv(raw: str) -> pd.DataFrame:
    if len(raw.encode("utf-8")) > MAX_BYTES or "\0" in raw:
        raise ValueError("Use a UTF-8 CSV up to 4 MB with no null bytes")
    try:
        reader = csv.reader(io.StringIO(raw.lstrip("\ufeff"), newline=""), strict=True)
        cols = [s.strip() for s in next(reader, [])]
        if (
            not 2 <= len(cols) <= MAX_COLS
            or len(set(cols)) != len(cols)
            or any(not s or len(s) > 100 or not s.isprintable() for s in cols)
        ):
            raise ValueError("Use 2–40 unique nonempty column names of at most 100 characters")
        rows = []
        for row in reader:
            if not row:
                continue
            if len(row) != len(cols) or any(len(s) > 2000 for s in row):
                raise ValueError("Check CSV column counts and limit cells to 2,000 characters")
            rows.append([v.strip() if v.strip() not in ("", "?") else None for v in row])
            if len(rows) > MAX_ROWS:
                raise ValueError("Use at most 3,000 data rows")
    except csv.Error as e:
        raise ValueError("Invalid CSV quoting or cell length") from e
    if len(rows) < 60:
        raise ValueError("At least 60 rows are needed for this check")
    return pd.DataFrame(rows, columns=cols)


def prepare_csv(raw: str, target: str, tasks: dict[str, str]):
    frame = _read_csv(raw)
    if target not in frame or frame[target].isna().any():
        raise ValueError("Choose a target column without missing values")
    labels = frame.pop(target)
    if (
        not isinstance(tasks, dict)
        or set(tasks) - set(frame)
        or any(k not in (*ACTIONS, "ignore", "auto") for k in tasks.values())
    ):
        raise ValueError("Invalid task, unknown column or target included as an input")
    if not 2 <= labels.nunique() <= 10 or labels.value_counts().min() < 6:
        raise ValueError(
            "Choose a classification target with 2–10 classes and at least 6 rows each"
        )
    y = pd.factorize(labels, sort=True)[0]
    x = frame.drop(columns=[c for c, v in tasks.items() if v == "ignore"])
    if not len(x.columns):
        raise ValueError("Keep at least one input column")
    # The target is used for stratification and evaluation only.
    fold = next(folds(x, y))
    train = list(fold.train)
    selected = []
    cats = []
    impute = []
    notices = []
    for name in x:
        action = tasks.get(name, "auto")
        tr = x[name].iloc[train]
        n = tr.nunique()
        if tr.equals(labels.iloc[train]):
            raise ValueError("An input is an exact training copy of the target. Exclude it.")
        if (
            action == "auto"
            and n / len(tr) > 0.75
            and re.search(r"(?:^|[ _.-])(id|uuid|key|index|serial|identifier|rowid)$", name.lower())
        ):
            notices.append({"column": name, "reason": "Possible identifier"})
            x = x.drop(columns=[name])
            continue
        if n < 2:
            notices.append({"column": name, "reason": "No training variation"})
            x = x.drop(columns=[name])
            continue
        numeric = pd.to_numeric(tr, errors="coerce")
        typed = numeric.notna().sum() == tr.notna().sum()
        if action == "auto":
            if not typed:
                if n > 100 or n / len(tr) > 0.75:
                    notices.append({"column": name, "reason": "Possible ID or free text"})
                    x = x.drop(columns=[name])
                    continue
                action = "encoding"
            else:
                action = "imputation" if tr.isna().any() else "transform"
        if action == "encoding":
            cats.append(name)
        else:
            values = pd.to_numeric(x[name], errors="coerce")
            if not typed or values.notna().sum() != x[name].notna().sum():
                raise ValueError("A numeric feature contains text. Specify categorical or ignore.")
            if np.isinf(values).any() or (values.abs() > 1e15).any():
                raise ValueError("Numeric inputs must be finite and within ±10^15")
            x[name] = values.astype(float)
            if action == "imputation":
                impute.append(name)
        selected.append((name, action))
    if not selected:
        raise ValueError("No usable inputs. Remove identifiers or provide varied features.")
    # Removing a free-text ID or normalizing numeric spelling can reveal duplicate records.
    groups = pd.util.hash_pandas_object(x, index=False).to_numpy()
    if np.intersect1d(groups[train], groups[list(fold.test)]).size:
        raise ValueError("Equivalent rows cross the split. Remove ID fields and deduplicate first.")
    src = Source(0, "Local CSV", "user", "local", 1, target, "", "", (), tuple(impute))
    return Table(src, x, y, tuple(cats), len(x)), fold, selected, notices


def apply_csv(
    raw: str,
    target: str,
    model: str,
    budget: float,
    agent: DecisionModel,
    policy: GainPolicy,
    tasks: dict[str, str] | None = None,
    screen_table: dict | None = None,
    positive_only: bool = False,
) -> dict:
    table, fold, selected, notices = prepare_csv(raw, target, {} if tasks is None else tasks)
    with threadpool_limits(limits=1):
        report = execute(
            selected,
            model,
            budget,
            policy,
            agent,
            lambda col: table.x[col].iloc[list(fold.train)],
            positive_only=positive_only,
        )
        evaluator = Evaluator(table, fold)
        choices = {r["column"]: r["after"] for r in report["decisions"]}
        prior = {r["column"]: r["before"] for r in report["decisions"]}
        if screen_table is not None:
            approved = {}
            for item in report["decisions"]:
                req = Request(item["task"], model, item["tag"])
                verdict = screen(screen_table, req, item["after"], item["inspected"])
                item["screen"] = verdict
                approved[item["column"]] = verdict["action"]
            report["selective"] = evaluator.pipeline(approved, model)
            report["abstentions"] = sum(r["screen"]["abstain"] for r in report["decisions"])
        report.update(
            pipeline=evaluator.pipeline(choices, model),
            default=evaluator.pipeline({}, model),
            schema=evaluator.pipeline(prior, model),
            n_train=len(fold.train),
            n_test=len(fold.test),
            skipped=notices,
            screening_columns=len(selected) + len(notices),
        )
    report["classifier_fits"] = evaluator.fits
    return report
