"""Synthetic generator (M-SYN, Roadmap B3 + B4).

B3 is the generator *framework*: a typed, validated parameter system and a
reproducible generator driven entirely by :class:`~aura_proto.common.seeds.SeedRegistry`
(no bare ``random``, no numpy dependency). It is deliberately minimal — just the
column kinds and distributions B4 needs.

B4 plants the three frozen regime cells. ``generate_cell_suite`` builds one
reproducible dataset whose columns instantiate:

- **PD-agree** — type-inference on a clean numeric column (correct decision fixed
  by schema; prior agrees);
- **DC-agree** — numeric transform on a skewed positive column (correct decision
  needs the distribution; prior agrees);
- **DC-conflict** — encoding of a numerically-encoded categorical with a
  numeric-sounding name (correct decision needs the data *and* the schema prior is
  misleading).

The planted ground truth (intended regime, conflict, known-correct label) is
recorded per cell. This is **construction only** — nothing here trains a model,
scores a decision, or discovers correctness; the structural identities are
enforced by :class:`~aura_proto.common.schemas.PlantedTruth`.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, model_validator

from aura_proto.common.schemas import Arm, Conflict, DecisionType, PlantedTruth, Regime
from aura_proto.common.seeds import SeedRegistry
from aura_proto.datasets.manager import ColumnSpec, Dataset, DatasetMetadata, InMemorySource

if TYPE_CHECKING:  # pragma: no cover - typing only
    import random

    from aura_proto.datasets.manager import Table

_FROZEN = ConfigDict(extra="forbid", frozen=True)


class ColumnKind(StrEnum):
    """The minimal set of column generators (kept small, B3)."""

    NORMAL = "normal"  # Gaussian float
    LOGNORMAL = "lognormal"  # skewed positive float (substrate for log transform)
    UNIFORM_INT = "uniform_int"  # integer in [low, high]
    CATEGORICAL = "categorical"  # string label drawn from `categories`
    ENCODED_CATEGORICAL = "encoded_categorical"  # int code that is logically categorical


_KIND_DTYPE: dict[ColumnKind, str] = {
    ColumnKind.NORMAL: "float",
    ColumnKind.LOGNORMAL: "float",
    ColumnKind.UNIFORM_INT: "int",
    ColumnKind.CATEGORICAL: "str",
    ColumnKind.ENCODED_CATEGORICAL: "int",
}


class ColumnPlan(BaseModel):
    """Typed parameters for generating one column."""

    model_config = _FROZEN

    name: str
    kind: ColumnKind
    semantic: str | None = None
    # Distribution parameters (used per kind; defaults keep unused ones harmless).
    mean: float = 0.0
    std: float = 1.0
    low: int = 0
    high: int = 1
    categories: tuple[str, ...] | None = None
    n_levels: int | None = None
    missing_rate: float = 0.0

    @model_validator(mode="after")
    def _check(self) -> ColumnPlan:
        if not 0.0 <= self.missing_rate <= 1.0:
            raise ValueError("missing_rate must be in [0, 1]")
        if self.std < 0:
            raise ValueError("std must be non-negative")
        if self.kind is ColumnKind.CATEGORICAL and not self.categories:
            raise ValueError("categorical column requires non-empty `categories`")
        if self.kind is ColumnKind.ENCODED_CATEGORICAL and (
            self.n_levels is None or self.n_levels < 2
        ):
            raise ValueError("encoded_categorical column requires `n_levels` >= 2")
        if self.kind is ColumnKind.UNIFORM_INT and self.low >= self.high:
            raise ValueError("uniform_int requires low < high")
        return self

    @property
    def dtype(self) -> str:
        return _KIND_DTYPE[self.kind]

    @property
    def logical_type(self) -> str | None:
        # A numerically-encoded categorical stores ints but is logically categorical.
        return "categorical" if self.kind is ColumnKind.ENCODED_CATEGORICAL else None

    def to_column_spec(self) -> ColumnSpec:
        return ColumnSpec(
            name=self.name,
            dtype=self.dtype,
            logical_type=self.logical_type,
            semantic=self.semantic,
        )


class GeneratorSpec(BaseModel):
    """Typed parameters for generating a whole dataset."""

    model_config = _FROZEN

    name: str
    n_rows: int
    columns: tuple[ColumnPlan, ...]
    domain: str | None = None
    target: str | None = None
    arm: Arm = Arm.SYNTHETIC

    @model_validator(mode="after")
    def _check(self) -> GeneratorSpec:
        if self.n_rows <= 0:
            raise ValueError("n_rows must be positive")
        if not self.columns:
            raise ValueError("at least one column is required")
        names = [c.name for c in self.columns]
        if len(names) != len(set(names)):
            raise ValueError("duplicate column names in spec")
        if self.target is not None and self.target not in names:
            raise ValueError(f"target {self.target!r} is not a generated column")
        return self


def _draw_column(plan: ColumnPlan, rng: random.Random, n: int) -> tuple[Any, ...]:
    if plan.kind is ColumnKind.NORMAL:
        return tuple(rng.gauss(plan.mean, plan.std) for _ in range(n))
    if plan.kind is ColumnKind.LOGNORMAL:
        return tuple(rng.lognormvariate(plan.mean, plan.std) for _ in range(n))
    if plan.kind is ColumnKind.UNIFORM_INT:
        return tuple(rng.randint(plan.low, plan.high) for _ in range(n))
    if plan.kind is ColumnKind.CATEGORICAL:
        cats = plan.categories or ()
        return tuple(rng.choice(cats) for _ in range(n))
    if plan.kind is ColumnKind.ENCODED_CATEGORICAL:
        levels = plan.n_levels or 2
        return tuple(rng.randint(0, levels - 1) for _ in range(n))
    raise ValueError(f"unsupported column kind: {plan.kind}")  # pragma: no cover - exhaustive


def _apply_missingness(
    values: tuple[Any, ...], plan: ColumnPlan, rng: random.Random
) -> tuple[Any, ...]:
    if plan.missing_rate <= 0.0:
        return values
    return tuple(None if rng.random() < plan.missing_rate else v for v in values)


class SyntheticGenerator:
    """Reproducible synthetic dataset generator.

    Generation is a deterministic function of ``(spec, seed registry base)``: each
    column draws from its own named seed stream, so the same spec and base seed
    always produce a dataset with the same content hash.
    """

    def __init__(self, spec: GeneratorSpec) -> None:
        self.spec = spec

    def generate(self, seeds: SeedRegistry | None = None, *, base_seed: int = 0) -> Dataset:
        registry = seeds if seeds is not None else SeedRegistry(base=base_seed)
        data: Table = {}
        for plan in self.spec.columns:
            value_rng = registry.python_rng(f"synthetic:{self.spec.name}:{plan.name}")
            values = _draw_column(plan, value_rng, self.spec.n_rows)
            if plan.missing_rate > 0.0:
                miss_rng = registry.python_rng(f"synthetic:{self.spec.name}:{plan.name}:missing")
                values = _apply_missingness(values, plan, miss_rng)
            data[plan.name] = values
        metadata = DatasetMetadata(
            dataset_id=self.spec.name,
            name=self.spec.name,
            arm=self.spec.arm,
            n_rows=self.spec.n_rows,
            columns=tuple(c.to_column_spec() for c in self.spec.columns),
            domain=self.spec.domain,
            target=self.spec.target,
        )
        return Dataset(metadata, InMemorySource(data))


# --- B4: planted cells --------------------------------------------------------


class PlantedCell(BaseModel):
    """A planted (feature, decision_type) cell carrying its ground truth."""

    model_config = _FROZEN

    feature: str
    decision_type: DecisionType
    truth: PlantedTruth


@dataclass(frozen=True)
class SyntheticDataset:
    """A generated dataset plus its planted-truth manifest."""

    dataset: Dataset
    planted: tuple[PlantedCell, ...]

    def planted_for(self, feature: str, decision_type: DecisionType) -> PlantedCell | None:
        for cell in self.planted:
            if cell.feature == feature and cell.decision_type is decision_type:
                return cell
        return None


# Canonical column names for the three-cell suite.
_PD_AGREE_FEATURE = "temperature_c"
_DC_AGREE_FEATURE = "income_usd"
_DC_CONFLICT_FEATURE = "region_code"
_TARGET_FEATURE = "label"

# Default tunable difficulty/conflict parameters for the discoverable cell suite.
# All are overridable on ``generate_cell_suite`` so the lead can sweep them.
# Region cardinality. At K≈8 the region identity is recoverable by a *proper*
# categorical encoding (one-hot/target) and a balanced design makes frequency
# encoding uninformative — so the cell is determinate and the planted one-hot is
# (acceptably) optimal. NB: under the frozen *tree* downstream, ordinal/numeric
# encoding of the codes is also fine, so the "schema-prior is wrong" H3 trap is not
# realizable here — see docs/questions.md Q-4B-6.
DEFAULT_N_CATEGORIES = 8
DEFAULT_CONFLICT_STRENGTH = 3.0  # magnitude of the (scrambled) region-identity effect on the target
DEFAULT_DIFFICULTY = 0.6  # label-noise scale; higher ⇒ harder, smaller Q gaps
_W_TEMP = 2.5  # weight of the (graded) temperature signal — PD-agree numeric component
_W_INCOME = 1.5  # weight of the (skewed) income signal — DC-agree component


def cell_suite_spec(
    name: str, n_rows: int, *, n_categories: int = DEFAULT_N_CATEGORIES
) -> GeneratorSpec:
    """The feature-generation spec for the three-cell suite (target computed separately).

    The target is **not** a generated column here: it is a deterministic function of
    these features (see :func:`generate_cell_suite`), so the planted decisions are
    genuinely downstream-discoverable. ``n_categories`` sets the DC-conflict region
    cardinality.
    """
    return GeneratorSpec(
        name=name,
        n_rows=n_rows,
        domain="synthetic",
        columns=(
            # PD-agree: a clean numeric measurement — type is fixed by schema.
            ColumnPlan(
                name=_PD_AGREE_FEATURE,
                kind=ColumnKind.NORMAL,
                mean=20.0,
                std=5.0,
                semantic="ambient temperature in degrees Celsius",
            ),
            # DC-agree: a skewed positive amount — correct transform needs the distribution.
            ColumnPlan(
                name=_DC_AGREE_FEATURE,
                kind=ColumnKind.LOGNORMAL,
                mean=10.0,
                std=1.0,
                semantic="household income in US dollars",
            ),
            # DC-conflict: a numerically-encoded categorical with a numeric-sounding name.
            ColumnPlan(
                name=_DC_CONFLICT_FEATURE,
                kind=ColumnKind.ENCODED_CATEGORICAL,
                n_levels=n_categories,
                semantic="regional index code (integer-valued identifier)",
            ),
        ),
    )


def _cell_manifest() -> tuple[PlantedCell, ...]:
    return (
        # PD-agree: a continuous measurement is numeric by schema; the prior agrees.
        PlantedCell(
            feature=_PD_AGREE_FEATURE,
            decision_type=DecisionType.TYPE_INFERENCE,
            truth=PlantedTruth(
                regime=Regime.PRIOR_DECIDABLE,
                conflict=Conflict.AGREE,
                known_correct="numeric",
                a_prior="numeric",
            ),
        ),
        # DC-agree: a skewed positive amount → log; the prior also leans log.
        PlantedCell(
            feature=_DC_AGREE_FEATURE,
            decision_type=DecisionType.TRANSFORM,
            truth=PlantedTruth(
                regime=Regime.DATA_CONTINGENT,
                conflict=Conflict.AGREE,
                known_correct="log",
                a_prior="log",
            ),
        ),
        # DC-conflict: nominal categorical stored as int; the schema prior wrongly
        # leans "leave as numeric", but the data needs one-hot (H3 trap).
        PlantedCell(
            feature=_DC_CONFLICT_FEATURE,
            decision_type=DecisionType.ENCODING,
            truth=PlantedTruth(
                regime=Regime.DATA_CONTINGENT,
                conflict=Conflict.CONFLICT,
                known_correct="one_hot",
                a_prior="leave_as_numeric",
            ),
        ),
    )


def _standardize(values: tuple[Any, ...]) -> list[float]:
    floats = [float(v) for v in values]
    mean = statistics.fmean(floats)
    sd = statistics.stdev(floats) if len(set(floats)) > 1 else 1.0
    return [(v - mean) / sd for v in floats]


def _region_effects(
    n_categories: int, conflict_strength: float, registry: SeedRegistry
) -> list[float]:
    """Per-category effect on the target, **scrambled** so it is non-monotonic in the code.

    Balanced ±``conflict_strength`` effects shuffled by a derived seed: a numeric/
    ordinal treatment of the code cannot recover this mapping (the H3 trap), and a
    balanced design also makes frequency encoding uninformative, while one-hot/target
    recover it exactly.
    """
    base = [conflict_strength if i % 2 == 0 else -conflict_strength for i in range(n_categories)]
    registry.python_rng("synthetic_cells:region_effects").shuffle(base)
    return base


def _compute_target(
    data: dict[str, tuple[Any, ...]],
    *,
    n_categories: int,
    conflict_strength: float,
    difficulty: float,
    registry: SeedRegistry,
) -> tuple[int, ...]:
    """Target = deterministic f(features) + tunable noise (leakage-free, seeded).

    Each cell's feature contributes an additive component recoverable only under its
    planted-correct treatment, so a wrong treatment measurably degrades downstream Q.
    """
    z_temp = _standardize(data[_PD_AGREE_FEATURE])  # graded → needs the numeric type
    log_income = tuple(math.log(max(float(v), 1e-9)) for v in data[_DC_AGREE_FEATURE])
    z_income = _standardize(log_income)  # any monotonic transform recovers this
    effects = _region_effects(n_categories, conflict_strength, registry)
    region = data[_DC_CONFLICT_FEATURE]

    noise_rng = registry.python_rng("synthetic_cells:label_noise")
    target: list[int] = []
    for i in range(len(z_temp)):
        signal = _W_TEMP * z_temp[i] + _W_INCOME * z_income[i] + effects[region[i]]
        target.append(1 if signal + difficulty * noise_rng.gauss(0.0, 1.0) > 0.0 else 0)
    return tuple(target)


def generate_cell_suite(
    seeds: SeedRegistry | None = None,
    *,
    base_seed: int = 0,
    n_rows: int = 400,
    name: str = "synthetic_cells",
    n_categories: int = DEFAULT_N_CATEGORIES,
    conflict_strength: float = DEFAULT_CONFLICT_STRENGTH,
    difficulty: float = DEFAULT_DIFFICULTY,
) -> SyntheticDataset:
    """Generate one reproducible, **downstream-discoverable** three-cell dataset.

    The target is a deterministic-plus-noise function of the features under their
    planted-correct treatments, so the oracle can discover each planted decision as
    (acceptably) optimal and a wrong treatment measurably degrades Q. ``conflict_strength``
    (the H3 trap magnitude), ``n_categories`` (region cardinality), and ``difficulty``
    (label noise) are tunable. Same inputs ⇒ identical content hash + planted manifest.
    """
    registry = seeds if seeds is not None else SeedRegistry(base=base_seed)
    features = SyntheticGenerator(
        cell_suite_spec(name, n_rows, n_categories=n_categories)
    ).generate(registry)
    data = features.load()
    data[_TARGET_FEATURE] = _compute_target(
        data,
        n_categories=n_categories,
        conflict_strength=conflict_strength,
        difficulty=difficulty,
        registry=registry,
    )
    columns = (*features.metadata.columns, ColumnSpec(name=_TARGET_FEATURE, dtype="int"))
    metadata = DatasetMetadata(
        dataset_id=name,
        name=name,
        arm=Arm.SYNTHETIC,
        n_rows=n_rows,
        columns=columns,
        domain="synthetic",
        target=_TARGET_FEATURE,
    )
    dataset = Dataset(metadata, InMemorySource(data))
    return SyntheticDataset(dataset=dataset, planted=_cell_manifest())


__all__ = [
    "DEFAULT_CONFLICT_STRENGTH",
    "DEFAULT_DIFFICULTY",
    "DEFAULT_N_CATEGORIES",
    "ColumnKind",
    "ColumnPlan",
    "GeneratorSpec",
    "PlantedCell",
    "SyntheticDataset",
    "SyntheticGenerator",
    "cell_suite_spec",
    "generate_cell_suite",
]
