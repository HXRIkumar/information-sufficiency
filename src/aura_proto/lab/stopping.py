"""Additional fixed policy. Permit fewer inspections if gains are nonpositive."""

from __future__ import annotations

import math

import numpy as np

from aura_proto.lab.selective import _batches, _effect


def flexible(rows: list[dict], budget: float = 0.25) -> dict:
    if not rows or not 0 <= budget <= 1:
        raise ValueError("Invalid capacity or population")
    taken = set()
    rates = {}
    capacity = 0
    for batch in _batches(rows):
        k = math.floor(len(batch) * budget)
        capacity += k
        chosen = {r["id"] for r in batch if r["rank"]["gain"] <= k and r["estimated_gain_pp"] > 0}
        taken.update(chosen)
        for r in batch:
            rates[r["id"]] = len(chosen) / len(batch)
    values = []
    calls = tokens = 0
    for r in rows:
        take = r["id"] in taken
        observed = r["ba"][r["summary" if take else "schema"]["action"]]
        prior = r["ba"][r["schema"]["action"]]
        gain = r["ba"][r["summary"]["action"]] - prior
        values.append(
            [observed, prior + rates[r["id"]] * gain, prior, r["ba"][r["default_action"]]]
        )
        calls += r["schema"]["calls"] + take * r["summary"]["calls"]
        tokens += r["schema"]["tokens"] + take * r["summary"]["tokens"]
    actual, random, schema, default = np.asarray(values).T
    effect = _effect(rows, 100 * (actual - random))
    return {
        "budget": budget,
        "capacity": capacity,
        "inspections": len(taken),
        "calls": calls,
        "tokens": tokens,
        "balanced_accuracy": _effect(rows, actual)["effect_pp"],
        "expected_random": _effect(rows, random)["effect_pp"],
        "vs_schema_pp": _effect(rows, 100 * (actual - schema))["effect_pp"],
        "vs_default_pp": _effect(rows, 100 * (actual - default))["effect_pp"],
        **effect,
    }
