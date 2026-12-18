"""Post-pilot analysis of an extra, explicitly charged training-catalogue flag."""

from __future__ import annotations

import hashlib
import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import fmean

from threadpoolctl import threadpool_limits

from aura_proto.lab.analysis import context, difference, interval, join
from aura_proto.lab.bundle import load_report
from aura_proto.lab.diagnostics import tie_probabilities
from aura_proto.lab.experiment import read, save
from aura_proto.lab.policy import Context, Example, GainPolicy, select

AGENTS = ("large", "small", "granite")


def flag(task: str, profile: dict) -> bool:
    """Derived only from the train profile, never outcomes, raw names or IDs."""
    if task not in {"encoding", "imputation"}:
        raise ValueError("Only primary tasks have a catalogue flag")
    if profile == {"status": "insufficient_observations"}:
        return False
    if task == "encoding":
        band = profile.get("distinct_band")
        if band not in ("1", "2", "3-8", "9-32", "33-128", "129+"):
            raise ValueError("Missing or incorrect distinct level band")
        return band not in ("1", "2")
    pct = profile.get("missing_pct")
    if type(pct) is not int or pct not in range(0, 101, 5):
        raise ValueError("Missing or incorrect rounded missingness")
    return pct >= 10


@dataclass(frozen=True)
class FlagContext(Context):
    extra: bool

    def features(self, variant="gain"):
        features = super().features(variant)
        if self.extra:
            features[f"catalogue_{self.request.task}_{self.request.model}"] = 1.0
        return features


def with_flag(row: dict, enabled: bool):
    c = context(row)
    return FlagContext(
        c.handle, c.request, c.prior, enabled and flag(c.request.task, row["profile"])
    )


def hindsight(keys: list, values: list[float], k: int) -> float:
    """Observed utility reference with uniform selection inside equal-input groups."""
    if len(values) != len(keys) or not 0 <= k <= len(values) or not keys:
        raise ValueError("Inconsistent reference population")
    groups = defaultdict(list)
    for key, value in zip(keys, values, strict=True):
        groups[key].append(value)
    pooled = sorted((fmean(groups[key]) for key in keys), reverse=True)
    return (math.fsum(pooled[:k]) - k * fmean(values)) / len(keys)


def lookup(batch: dict, actions: dict[str, str]) -> float:
    columns = batch["columns"]
    if set(columns) != set(actions) or len(actions) != len(columns):
        raise ValueError("Pipeline population changed")
    key = [actions[name] for name in columns]
    hits = [p["balanced_accuracy"] for p in batch["plans"] if p["actions"] == key]
    if len(hits) != 1:
        raise ValueError("Expected one previously scored action plan")
    return hits[0]


def estimate(batches: list[dict], metric: str):
    families = defaultdict(lambda: defaultdict(list))
    for batch in batches:
        families[batch["group"]][batch["source"]].append(batch[metric])
    effect = {g: fmean(fmean(s) for s in sources.values()) for g, sources in families.items()}
    return {
        "effect_pp": fmean(effect.values()),
        "groups": effect,
        "interval_pp": interval(list(effect.values())),
    }


def fit(rows, enabled):
    examples = [
        Example(with_flag(r, enabled), r["group"], r["partition"], 100 * difference(r))
        for r in rows
    ]
    return GainPolicy.fit(examples)


def compare(rows: list[dict], measured: dict, original: dict):
    eligible = [r for r in rows if r["task"] != "transform"]
    train = [r for r in eligible if r["partition"] == "development"]
    test = [r for r in eligible if r["partition"] == "evaluation"]
    if not test or len(train) + len(test) != len(eligible):
        raise ValueError("Invalid partition")
    if {r["group"] for r in train} & {r["group"] for r in test}:
        raise ValueError("A development group crosses the evaluation split")
    control = fit(train, False)
    augmented = fit(train, True)
    base = {r["id"]: r for r in original["rows"]}
    batches = defaultdict(list)
    fields = {}
    for r in test:
        key = (r["source"], r["fold"], r["column"])
        meta = flag(r["task"], r["profile"])
        if fields.setdefault(key, meta) != meta:
            raise ValueError("A catalogue flag changed with the classifier")
        batches[r["source"], r["fold"], r["model"]].append(r)
    if set(base) != {r["id"] for r in test} or len(base) != len(test):
        raise ValueError("Mismatched primary population")
    if set(batches) != set(measured):
        raise ValueError("Mismatched pipeline batches")
    records = []
    for unit, members in sorted(batches.items()):
        pipeline = measured[unit]
        initial = [with_flag(r, False) for r in members]
        extra = [with_flag(r, True) for r in members]
        scores = augmented.predict(extra)
        old = control.predict(initial)
        n = len(members)
        k = n // 4
        selected = select(extra, scores, 0.25)
        previous = select(initial, old, 0.25)
        old_expected = {r["id"] for r in members if base[r["id"]]["rank"]["gain"] <= k}
        if old_expected != previous or any(
            not math.isclose(v, base[c.handle]["estimated_gain_pp"], abs_tol=1e-10)
            for v, c in zip(old, initial, strict=True)
        ):
            raise ValueError("Zero-flag control did not recover the original ranking")
        if len(selected) != k or len(previous) != k:
            raise ValueError("Mismatched inspection count")
        take = [int(c.handle in selected) for c in extra]
        prior = [int(c.handle in previous) for c in extra]
        keys = [c.request for c in initial]
        plus = [(c.request, c.extra) for c in extra]
        # Scoring begins after both selections have been fixed.
        gains = [100 * difference(r) for r in members]
        bound = hindsight(keys, gains, k)
        refined = hindsight(plus, gains, k)
        if bound > refined + 1e-10 or refined > hindsight(list(range(n)), gains, k) + 1e-10:
            raise ValueError("Invalid ordering of information references")

        def relative(probs, gains=gains, rate=k / n):
            return fmean((p - rate) * v for p, v in zip(probs, gains, strict=True))

        def whole(selection, pipeline=pipeline, members=members):
            mapping = {
                r["column"]: r["summary" if r["id"] in selection else "schema"]["action"]
                for r in members
            }
            return lookup(pipeline, mapping)

        score = whole(selected)
        before = whole(previous)
        if not math.isclose(
            before, pipeline["policies"]["gain"]["balanced_accuracy"], abs_tol=1e-12
        ):
            raise ValueError("Original whole pipeline could not be recovered")
        records.append(
            {
                "group": members[0]["group"],
                "source": unit[0],
                "fold": unit[1],
                "model": unit[2],
                "n": n,
                "inspections": k,
                "flags": dict(
                    zip([c.handle for c in extra], [c.extra for c in extra], strict=True)
                ),
                "previous": sorted(previous),
                "selected": sorted(selected),
                "replaced": len(selected - previous),
                "original_constant": len(set(keys)) == 1,
                "new_constant": len(set(plus)) == 1,
                "original_reference": bound,
                "new_reference": refined,
                "vs_uniform": relative(take),
                "vs_original": relative(take) - relative(prior),
                "ties_vs_uniform": relative(tie_probabilities(scores, k)),
                "whole_vs_uniform": 100
                * (score - pipeline["policies"]["random"]["balanced_accuracy"]),
                "whole_vs_original": 100 * (score - before),
            }
        )
    result = {
        name: estimate(records, name)
        for name in (
            "original_reference",
            "new_reference",
            "vs_uniform",
            "vs_original",
            "ties_vs_uniform",
            "whole_vs_uniform",
            "whole_vs_original",
        )
    }
    if not math.isclose(
        result["original_reference"]["effect_pp"], original["bounds"]["context_pp"], abs_tol=1e-10
    ):
        raise ValueError("Schema reference does not agree with the pilot")
    for count in ("n", "inspections", "replaced", "original_constant", "new_constant"):
        result[count] = sum(r[count] for r in records)
    result.update(
        batches=len(records),
        flags=len(fields),
        positive_flags=sum(fields.values()),
        policy=asdict(augmented),
        records=records,
    )
    return result


def run(folder: Path, records: Path, composed: Path, out: Path):
    report = load_report(folder)
    sha = hashlib.sha256((folder / "study.json").read_bytes()).hexdigest()
    measured = defaultdict(dict)
    for i, src in report["sources"].items():
        if src["partition"] != "evaluation":
            continue
        entry = read(composed / "batches" / f"{i}.json")
        if entry["study"] != sha or entry["source"] != int(i):
            raise ValueError("Different study in the whole-pipeline records")
        for row in entry["results"]:
            if row["scope"] != "primary" or row["agent"] not in AGENTS:
                continue
            group = measured[row["agent"]]
            key = row["source"], row["fold"], row["model"]
            if key in group or row["source"] != int(i):
                raise ValueError("Invalid pipeline batch")
            group[key] = row
    results = {}
    with threadpool_limits(limits=1):
        for name in AGENTS:
            results[name] = compare(
                join(records, name), measured[name], report["studies"][name]["primary"]
            )
            print(
                name,
                results[name]["vs_uniform"]["effect_pp"],
                results[name]["whole_vs_uniform"]["effect_pp"],
            )
    payload = {
        "study": sha,
        "code": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "studies": results,
    }
    save(out, payload)
    return payload
