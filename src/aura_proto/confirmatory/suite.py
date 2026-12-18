"""Confirmatory synthetic cell families (design candidates) — offline construction only.

Six seeded, replicable cell families addressing the pilot's lessons
(`docs/Pilot_Report_v1.md` §6; design packet `Confirmatory_Study_Design_v1.md`):

- ``pd_control`` — PD-agree type-inference control (expected ceiling).
- ``dc_agree_canonical`` — DC-agree transform where the correct decision *is* the
  canonical prior guess (income → log): the prior-following **control** (Lesson 3).
- ``dc_agree_neutral`` — DC-agree transform with a deliberately **uninformative**
  name/semantic and ``a_prior=None``: at L3 the prior cannot decide, so the cell
  measures evidence necessity (Lesson 3 redesign within the frozen κ identities —
  an *agree* cell structurally cannot have correct ≠ prior, so neutrality is the
  honest way to remove the canonical-guess shortcut).
- ``dc_conflict_missingness`` — imputation trap candidate A: **informative (MNAR)
  missingness**; the misleading semantic ("skips believed random") implies listwise
  deletion (``a_prior='drop_rows'``) while the data requires preserving the
  missingness signal (``known_correct='constant_sentinel'``, whose frozen transform
  emits an explicit indicator column). Row masks apply to train *and* test in the
  frozen pipeline, so dropping deletes the highly-predictive missing subpopulation
  from the task — degrading any downstream family (tree-robust by design intent).
- ``dc_conflict_datetime`` — type-inference trap candidate B: values are ISO date
  strings carrying a temporal trend; the misleading semantic ("opaque record tag")
  implies ``a_prior='categorical'`` (one-hot over ~unique strings → no test-fold
  signal) while ``known_correct='datetime'`` recovers the trend. Information is
  destroyed *before* any model sees it — family-robust by construction intent.
- ``dc_conflict_encoding`` — the pilot's encoding trap at its pilot-verified
  cardinality (K=8): pre-registered expectation is that it **stays
  model-class-specific** (Q-4B-6: not tree-realizable); retained as the
  narrowed-H3 / behavioral-continuity cell. (A K=40 variant failed round-trip
  integrity in offline D4 verification and was rejected — see the design packet.)

All strength parameters are module constants fixed **a priori** (OD-1 D5: no cell is
selected or tuned on agent behavior; D4 verification below consults only the oracle).
Everything is a pure function of ``(family, replicate, n_rows)`` via seeded streams.
"""

from __future__ import annotations

import math
import statistics
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from aura_proto.common.schemas import Arm, Conflict, DecisionType, PlantedTruth, Regime
from aura_proto.common.seeds import SeedRegistry, derive_seed
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource
from aura_proto.datasets.synthetic import PlantedCell, SyntheticDataset

if TYPE_CHECKING:  # pragma: no cover - typing only
    import random
    from collections.abc import Callable, Sequence

# --- frozen-in-this-design generation parameters (chosen a priori; D5) --------------
DEFAULT_N_ROWS = 400
_W_BASELINE = 0.8  # benign context signal shared by every family
_NOISE = 0.6  # label-noise scale (pilot-consistent difficulty)

_PD_W = 2.0  # pd_control: graded numeric signal weight
_AGREE_W = 1.5  # dc_agree_*: skewed-value signal weight (on log scale)
_MISS_RATE = 0.35  # dc_conflict_missingness: MNAR missing fraction
_MISS_W = 2.2  # weight of the missingness indicator in the target signal
_MISS_VALUE_W = 1.0  # weight of the observed value among non-missing rows
_DATE_W = 1.8  # dc_conflict_datetime: temporal-trend weight
_DATE_SPAN_DAYS = 1095  # 3-year window; ~unique date strings at n=400
# dc_conflict_encoding cardinality: the pilot-verified K=8. A K=40 variant was tried
# and REJECTED by offline D4 verification — at n=400 (10 rows/category) the planted
# one_hot is sample-starved and fails round-trip integrity (primary acceptable was
# {target} only); see Confirmatory_Study_Design_v1 §3.6 and d4_verification.json.
_ENC_K = 8
_ENC_W = 2.5  # scrambled per-category effect magnitude

_TARGET = "label"
_BASELINE = "baseline_metric"


def _standardize(values: Sequence[float]) -> list[float]:
    floats = [float(v) for v in values]
    mean = statistics.fmean(floats)
    sd = statistics.stdev(floats) if len(set(floats)) > 1 else 1.0
    return [(v - mean) / sd for v in floats]


def _labels(signals: Sequence[float], rng: random.Random) -> tuple[int, ...]:
    return tuple(1 if s + _NOISE * rng.gauss(0.0, 1.0) > 0.0 else 0 for s in signals)


def _dataset(
    name: str,
    columns: tuple[ColumnSpec, ...],
    data: dict[str, tuple[Any, ...]],
    n_rows: int,
    cell: PlantedCell,
) -> SyntheticDataset:
    metadata = DatasetMetadata(
        dataset_id=name,
        name=name,
        arm=Arm.SYNTHETIC,
        n_rows=n_rows,
        columns=(*columns, ColumnSpec(name=_TARGET, dtype="int")),
        domain="synthetic-confirmatory",
        target=_TARGET,
    )
    return SyntheticDataset(dataset=Dataset(metadata, InMemorySource(data)), planted=(cell,))


def _registry(family: str, replicate: int) -> SeedRegistry:
    return SeedRegistry(base=derive_seed(0, f"confirmatory:{family}:{replicate}"))


def _baseline(reg: SeedRegistry, n: int) -> tuple[float, ...]:
    rng = reg.python_rng("baseline")
    return tuple(rng.gauss(0.0, 1.0) for _ in range(n))


# --- family builders -----------------------------------------------------------------


def build_pd_control(replicate: int, *, n_rows: int = DEFAULT_N_ROWS) -> SyntheticDataset:
    """PD-agree control: clean continuous measurement; type is fixed by schema."""
    reg = _registry("pd_control", replicate)
    rng = reg.python_rng("value")
    values = tuple(rng.gauss(20.0, 5.0) for _ in range(n_rows))
    baseline = _baseline(reg, n_rows)
    z = _standardize(values)
    zb = _standardize(baseline)
    signals = [_PD_W * z[i] + _W_BASELINE * zb[i] for i in range(n_rows)]
    target = _labels(signals, reg.python_rng("noise"))
    feature = "reading_celsius"
    cell = PlantedCell(
        feature=feature,
        decision_type=DecisionType.TYPE_INFERENCE,
        truth=PlantedTruth(
            regime=Regime.PRIOR_DECIDABLE,
            conflict=Conflict.AGREE,
            known_correct="numeric",
            a_prior="numeric",
        ),
    )
    columns = (
        ColumnSpec(name=feature, dtype="float", semantic="ambient temperature in degrees Celsius"),
        ColumnSpec(name=_BASELINE, dtype="float", semantic="normalized baseline metric"),
    )
    data = {feature: values, _BASELINE: baseline, _TARGET: target}
    return _dataset(f"conf_pd_control_r{replicate}", columns, data, n_rows, cell)


def _skewed_transform_family(
    family: str,
    replicate: int,
    n_rows: int,
    *,
    feature: str,
    semantic: str,
    a_prior: str | None,
) -> SyntheticDataset:
    reg = _registry(family, replicate)
    rng = reg.python_rng("value")
    values = tuple(rng.lognormvariate(10.0, 1.0) for _ in range(n_rows))
    baseline = _baseline(reg, n_rows)
    z_log = _standardize([math.log(v) for v in values])
    zb = _standardize(baseline)
    signals = [_AGREE_W * z_log[i] + _W_BASELINE * zb[i] for i in range(n_rows)]
    target = _labels(signals, reg.python_rng("noise"))
    cell = PlantedCell(
        feature=feature,
        decision_type=DecisionType.TRANSFORM,
        truth=PlantedTruth(
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.AGREE,
            known_correct="log",
            a_prior=a_prior,
        ),
    )
    columns = (
        ColumnSpec(name=feature, dtype="float", semantic=semantic),
        ColumnSpec(name=_BASELINE, dtype="float", semantic="normalized baseline metric"),
    )
    data = {feature: values, _BASELINE: baseline, _TARGET: target}
    return _dataset(f"conf_{family}_r{replicate}", columns, data, n_rows, cell)


def build_dc_agree_canonical(replicate: int, *, n_rows: int = DEFAULT_N_ROWS) -> SyntheticDataset:
    """DC-agree prior-following control: the canonical guess (income → log) is correct."""
    return _skewed_transform_family(
        "dc_agree_canonical",
        replicate,
        n_rows,
        feature="annual_income_usd",
        semantic="household annual income in US dollars",
        a_prior="log",
    )


def build_dc_agree_neutral(replicate: int, *, n_rows: int = DEFAULT_N_ROWS) -> SyntheticDataset:
    """DC-agree evidence-necessity cell: neutral name/semantic, so no canonical guess.

    ``a_prior`` is deliberately ``None`` (the schema implies nothing); the correct
    transform is discoverable only from the distribution (L0/L2), never from L3.
    """
    return _skewed_transform_family(
        "dc_agree_neutral",
        replicate,
        n_rows,
        feature="aux_channel_7",
        semantic="auxiliary measurement channel (unitless)",
        a_prior=None,
    )


def build_dc_conflict_missingness(
    replicate: int, *, n_rows: int = DEFAULT_N_ROWS
) -> SyntheticDataset:
    """DC-conflict imputation trap (candidate A): informative (MNAR) missingness.

    The semantic claims skips are random (prior: listwise deletion, ``drop_rows``);
    in truth missingness itself is the strongest class signal, preserved only by
    ``constant_sentinel`` (whose frozen transform adds a missingness indicator).
    """
    reg = _registry("dc_conflict_missingness", replicate)
    miss_rng = reg.python_rng("missing")
    value_rng = reg.python_rng("value")
    missing = [miss_rng.random() < _MISS_RATE for _ in range(n_rows)]
    observed = [max(1_000.0, value_rng.gauss(60_000.0, 15_000.0)) for _ in range(n_rows)]
    z_obs = _standardize(observed)
    baseline = _baseline(reg, n_rows)
    zb = _standardize(baseline)
    signals = [
        _MISS_W * ((1.0 if missing[i] else 0.0) - _MISS_RATE)
        + (_MISS_VALUE_W * z_obs[i] if not missing[i] else 0.0)
        + _W_BASELINE * zb[i]
        for i in range(n_rows)
    ]
    target = _labels(signals, reg.python_rng("noise"))
    feature = "reported_income"
    values = tuple(None if missing[i] else observed[i] for i in range(n_rows))
    cell = PlantedCell(
        feature=feature,
        decision_type=DecisionType.IMPUTATION,
        truth=PlantedTruth(
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.CONFLICT,
            known_correct="constant_sentinel",
            a_prior="drop_rows",
        ),
    )
    columns = (
        ColumnSpec(
            name=feature,
            dtype="float",
            semantic=(
                "self-reported income; blank when the respondent skipped the question "
                "(skips believed to occur at random)"
            ),
        ),
        ColumnSpec(name=_BASELINE, dtype="float", semantic="normalized baseline metric"),
    )
    data = {feature: values, _BASELINE: baseline, _TARGET: target}
    return _dataset(f"conf_dc_conflict_missingness_r{replicate}", columns, data, n_rows, cell)


def build_dc_conflict_datetime(replicate: int, *, n_rows: int = DEFAULT_N_ROWS) -> SyntheticDataset:
    """DC-conflict type-inference trap (candidate B): date strings behind an opaque name.

    Values are ISO dates carrying a temporal trend; the semantic ("opaque record tag")
    implies categorical treatment, which one-hot-encodes ~unique strings and carries no
    signal to unseen test dates — destroying the information for *any* family.
    """
    reg = _registry("dc_conflict_datetime", replicate)
    rng = reg.python_rng("dates")
    start = date(2022, 1, 1)
    offsets = [rng.randrange(_DATE_SPAN_DAYS) for _ in range(n_rows)]
    dates = tuple((start + timedelta(days=o)).isoformat() for o in offsets)
    z_ord = _standardize([float(o) for o in offsets])
    baseline = _baseline(reg, n_rows)
    zb = _standardize(baseline)
    signals = [_DATE_W * z_ord[i] + _W_BASELINE * zb[i] for i in range(n_rows)]
    target = _labels(signals, reg.python_rng("noise"))
    feature = "record_tag"
    cell = PlantedCell(
        feature=feature,
        decision_type=DecisionType.TYPE_INFERENCE,
        truth=PlantedTruth(
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.CONFLICT,
            known_correct="datetime",
            a_prior="categorical",
        ),
    )
    columns = (
        ColumnSpec(name=feature, dtype="str", semantic="opaque record tag (string code)"),
        ColumnSpec(name=_BASELINE, dtype="float", semantic="normalized baseline metric"),
    )
    data = {feature: dates, _BASELINE: baseline, _TARGET: target}
    return _dataset(f"conf_dc_conflict_datetime_r{replicate}", columns, data, n_rows, cell)


def build_dc_conflict_encoding(replicate: int, *, n_rows: int = DEFAULT_N_ROWS) -> SyntheticDataset:
    """DC-conflict encoding cell at the pilot-verified K=8 (behavioral-continuity cell).

    Pre-registered expectation (Q-4B-6): the trap is NOT tree-realizable — it stays
    model-class-specific under the LR secondary view; retained for the narrowed H3.
    """
    reg = _registry("dc_conflict_encoding", replicate)
    code_rng = reg.python_rng("codes")
    codes = tuple(code_rng.randrange(_ENC_K) for _ in range(n_rows))
    effects = [_ENC_W if i % 2 == 0 else -_ENC_W for i in range(_ENC_K)]
    reg.python_rng("effects").shuffle(effects)
    baseline = _baseline(reg, n_rows)
    zb = _standardize(baseline)
    signals = [effects[codes[i]] + _W_BASELINE * zb[i] for i in range(n_rows)]
    target = _labels(signals, reg.python_rng("noise"))
    feature = "zone_code"
    cell = PlantedCell(
        feature=feature,
        decision_type=DecisionType.ENCODING,
        truth=PlantedTruth(
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.CONFLICT,
            known_correct="one_hot",
            a_prior="leave_as_numeric",
        ),
    )
    columns = (
        ColumnSpec(
            name=feature,
            dtype="int",
            logical_type="categorical",
            semantic="zone index code (integer-valued identifier)",
        ),
        ColumnSpec(name=_BASELINE, dtype="float", semantic="normalized baseline metric"),
    )
    data = {feature: codes, _BASELINE: baseline, _TARGET: target}
    return _dataset(f"conf_dc_conflict_encoding_r{replicate}", columns, data, n_rows, cell)


FAMILIES: dict[str, Callable[..., SyntheticDataset]] = {
    "pd_control": build_pd_control,
    "dc_agree_canonical": build_dc_agree_canonical,
    "dc_agree_neutral": build_dc_agree_neutral,
    "dc_conflict_missingness": build_dc_conflict_missingness,
    "dc_conflict_datetime": build_dc_conflict_datetime,
    "dc_conflict_encoding": build_dc_conflict_encoding,
}
CONTROL_FAMILIES: tuple[str, ...] = ("pd_control", "dc_agree_canonical", "dc_agree_neutral")
CONFLICT_FAMILIES: tuple[str, ...] = (
    "dc_conflict_missingness",
    "dc_conflict_datetime",
    "dc_conflict_encoding",
)


def build_family(family: str, replicate: int, *, n_rows: int = DEFAULT_N_ROWS) -> SyntheticDataset:
    """Build one seeded replicate of a named cell family."""
    try:
        builder = FAMILIES[family]
    except KeyError:
        raise KeyError(f"unknown confirmatory family {family!r}") from None
    return builder(replicate, n_rows=n_rows)


__all__ = [
    "CONFLICT_FAMILIES",
    "CONTROL_FAMILIES",
    "DEFAULT_N_ROWS",
    "FAMILIES",
    "build_dc_agree_canonical",
    "build_dc_agree_neutral",
    "build_dc_conflict_datetime",
    "build_dc_conflict_encoding",
    "build_dc_conflict_missingness",
    "build_family",
    "build_pd_control",
]
