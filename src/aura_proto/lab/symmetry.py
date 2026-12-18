"""Exact whole-pipeline references under within-context permutation invariance."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from itertools import combinations
from statistics import fmean

from aura_proto.lab.inner_run import match
from aura_proto.lab.metadata import flag


def references(keys, priorities, k: int, scores: dict[tuple[int, ...], float]) -> dict:
    """Average over allocations, not just over distinct action plans.

    For a fixed count from each indistinguishable class, every subset is
    reachable from any other by permuting within classes. An invariant
    distribution is uniform conditional on those counts. Its mean is a convex
    combination of class-count means, regardless of pipeline interactions.
    """
    n = len(keys)
    if (
        n == 0
        or len(priorities) != n
        or not 0 <= k <= n
        or not all(map(math.isfinite, priorities))
        or math.comb(n, k) > 100_000
        or len(scores) != math.comb(n, k)
    ):
        raise ValueError("Invalid subset scores or priorities")
    classes = {}
    first = {}
    for key, score in zip(keys, priorities, strict=True):
        classes.setdefault(key, len(classes))
        if first.setdefault(key, score) != score:
            raise ValueError("Equal contexts received different priorities")
    ranked = sorted(priorities, reverse=True)
    top = ranked[:k]
    orbits = defaultdict(list)
    ties = []
    for take in combinations(range(n), k):
        if take not in scores or not 0 <= scores[take] <= 1:
            raise ValueError("Incomplete pipeline scores")
        counts = [0] * len(classes)
        for i in take:
            counts[classes[keys[i]]] += 1
        orbits[tuple(counts)].append(scores[take])
        if sorted((priorities[i] for i in take), reverse=True) == top:
            ties.append(scores[take])
    sizes = Counter(keys)
    for vector, rows in orbits.items():
        if len(rows) != math.prod(
            math.comb(sizes[key], vector[index]) for key, index in classes.items()
        ):
            raise ValueError("Inconsistent within-class allocation counts")
    expected = fmean(scores.values())
    upper = max(fmean(v) for v in orbits.values())
    tied = fmean(ties)
    best = max(scores.values())
    if max(tied, expected) > upper + 1e-12 or upper > best + 1e-12:
        raise ValueError("An empirical symmetry reference is inconsistent")
    if len(classes) == 1:
        match(upper, expected)
    return {
        "uniform": expected,
        "context_best": upper,
        "equal_cutoff": tied,
        "best": best,
        "classes": len(classes),
        "count_vectors": len(orbits),
        "tie_allocations": len(ties),
    }


def batch(rows: list[dict], record: dict):
    lookup = {r["column"]: r for r in rows}
    if len(lookup) != len(rows) or set(lookup) != set(record["columns"]):
        raise ValueError("Missing decision columns")
    rows = [lookup[c] for c in record["columns"]]
    if len(rows) != len(lookup):
        raise ValueError("Repeated column in plan")
    n = len(rows)
    k = n // 4
    plans = {tuple(p["actions"]): p["balanced_accuracy"] for p in record["plans"]}
    counts = Counter()
    scores = {}
    for take in combinations(range(n), k):
        actions = tuple(
            r["summary" if j in take else "schema"]["action"] for j, r in enumerate(rows)
        )
        counts[actions] += 1
        scores[take] = plans[actions]
    if (
        len(plans) != len(record["plans"])
        or len(scores) != record["allocations"]
        or counts != {tuple(p["actions"]): p["multiplicity"] for p in record["plans"]}
    ):
        raise ValueError("Incomplete or duplicated action plans")
    selected = tuple(i for i, r in enumerate(rows) if r["rank"]["gain"] <= k)
    fixed = scores[selected]
    keys = [(r["task"], r["model"], r["request"]["tag"]) for r in rows]
    seen = {}
    for key, r in zip(keys, rows, strict=True):
        if seen.setdefault(key, r["schema"]) != r["schema"]:
            raise ValueError("Initial model responses diverged")
    priorities = [r["estimated_gain_pp"] for r in rows]
    result = references(keys, priorities, k, scores)
    for policy, v in [
        ("gain", fixed),
        ("random", result["uniform"]),
        ("hindsight", result["best"]),
    ]:
        match(record["policies"][policy]["balanced_accuracy"], v)
    result["fixed"] = fixed
    result["allocations"] = len(scores)
    if record["agent"] != "portable":
        refined = [(*key, flag(r["task"], r["profile"])) for key, r in zip(keys, rows, strict=True)]
        augmented = references(refined, priorities, k, scores)
        result["flag_best"] = augmented["context_best"]
        if result["flag_best"] + 1e-12 < result["context_best"]:
            raise ValueError("Extra information reduced the hindsight opportunity")
    return result
