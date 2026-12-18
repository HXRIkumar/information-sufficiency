"""Representation builder (M-REP, Roadmap C3 + C4).

Deterministically renders the agent-facing view ``R_ℓ(d)`` of a decision instance
at every information level ``L0..L4`` (Methodology v1 sec.6, Prototype Design v1
sec.6). The builder is a **pure function of ``(dataset, feature, level,
render_seed)``**: the only stochastic step (the L1 row sample) draws from a seed
derived via :func:`aura_proto.common.seeds.derive_seed`, so renders are exactly
reproducible.

The renderer is the **evidence boundary**. Everything present at ``L0/L1/L2`` and
absent at ``L3`` is the "dataset-specific evidence" whose necessity the study
measures; ``L4`` additionally strips column names and semantics. The renderer uses
a column's *storage dtype* only and never reads truth-side fields
(``logical_type``), so the planted regime/conflict label is never leaked into the
view (see ``docs/implementation_decisions.md``).

This module is measurement-side. It imports no oracle/labeling/agent code.
"""

from __future__ import annotations

import math
import random
import statistics
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from aura_proto.common.schemas import InfoLevel
from aura_proto.common.seeds import derive_seed
from aura_proto.datasets.manager import NUMERIC_DTYPES, Dataset
from aura_proto.representation.levels import LEVEL_SPECS, LevelSpec

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.datasets.manager import Table

_FROZEN = ConfigDict(extra="forbid", frozen=True)

# Default L1 sample size (deferred ladder parameter, Methodology v1 sec.22 Q4).
DEFAULT_SAMPLE_SIZE = 10
# Default number of top categories surfaced in categorical L2 statistics.
DEFAULT_TOP_K = 5


class ColumnView(BaseModel):
    """A column as exposed at a given level. ``name``/``semantic`` are ``None`` at L4."""

    model_config = _FROZEN

    index: int
    is_feature: bool
    dtype: str
    name: str | None = None
    semantic: str | None = None


class NumericStats(BaseModel):
    """Aggregate statistics for a numeric-storage column (no individual records)."""

    model_config = _FROZEN

    kind: Literal["numeric"] = "numeric"
    count: int
    n_missing: int
    n_unique: int
    minimum: float | None = None
    maximum: float | None = None
    mean: float | None = None
    stdev: float | None = None
    median: float | None = None
    q25: float | None = None
    q75: float | None = None


class CategoricalStats(BaseModel):
    """Aggregate statistics for a categorical-storage column (no individual records)."""

    model_config = _FROZEN

    kind: Literal["categorical"] = "categorical"
    count: int
    n_missing: int
    n_unique: int
    top: tuple[tuple[str, int], ...] = ()  # (value repr, frequency), most frequent first


class ColumnStats(BaseModel):
    """Per-column L2 statistics, tagged by storage kind."""

    model_config = _FROZEN

    index: int
    name: str
    stats: NumericStats | CategoricalStats = Field(discriminator="kind")


class Relation(BaseModel):
    """A cheap pairwise relation between two numeric columns (L2 only)."""

    model_config = _FROZEN

    a_index: int
    b_index: int
    a_name: str
    b_name: str
    kind: Literal["pearson"] = "pearson"
    value: float


class Representation(BaseModel):
    """The agent-facing view of an instance at one information level.

    Re-derivable from ``(dataset, feature, level, render_seed)``; carries the
    feature identity for evaluation joins, but its rendered content respects the
    level (e.g. names are absent at L4).
    """

    model_config = _FROZEN

    level: InfoLevel
    dataset_id: str
    dataset_version: str
    feature: str
    feature_index: int
    render_seed: int
    n_rows_total: int
    n_rows_shown: int | None = None
    columns: tuple[ColumnView, ...] = ()
    rows: tuple[tuple[Any, ...], ...] | None = None  # aligned to `columns`; L0/L1 only
    statistics: tuple[ColumnStats, ...] | None = None  # L2 only
    relations: tuple[Relation, ...] | None = None  # L2 only

    @property
    def spec(self) -> LevelSpec:
        return LEVEL_SPECS[self.level]

    def render_text(self) -> str:
        """A deterministic, canonical textual serialization of exactly this view."""
        return _render_text(self)


# --- statistics helpers (pure, deterministic) ---------------------------------


def _is_numeric_storage(dtype: str) -> bool:
    return dtype in NUMERIC_DTYPES


def _numeric_stats(values: Sequence[Any]) -> NumericStats:
    present = [v for v in values if v is not None]
    n_missing = len(values) - len(present)
    if not present:
        return NumericStats(count=0, n_missing=n_missing, n_unique=0)
    floats = [float(v) for v in present]
    quartiles: list[float] | None = None
    if len(set(floats)) >= 2 and len(floats) >= 2:
        # statistics.quantiles needs >= 2 points; guard degenerate (constant) columns.
        quartiles = statistics.quantiles(floats, n=4, method="inclusive")
    return NumericStats(
        count=len(present),
        n_missing=n_missing,
        n_unique=len(set(present)),
        minimum=min(floats),
        maximum=max(floats),
        mean=statistics.fmean(floats),
        stdev=statistics.stdev(floats) if len(floats) >= 2 else None,
        median=statistics.median(floats),
        q25=quartiles[0] if quartiles else None,
        q75=quartiles[2] if quartiles else None,
    )


def _categorical_stats(values: Sequence[Any], top_k: int) -> CategoricalStats:
    present = [v for v in values if v is not None]
    n_missing = len(values) - len(present)
    counts: dict[str, int] = {}
    for v in present:
        key = str(v)
        counts[key] = counts.get(key, 0) + 1
    # Deterministic order: by descending frequency, then by value for ties.
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return CategoricalStats(
        count=len(present),
        n_missing=n_missing,
        n_unique=len(counts),
        top=tuple(ordered[:top_k]),
    )


def _pearson(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    mx = statistics.fmean(xs)
    my = statistics.fmean(ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None  # a constant column has no defined correlation
    return sxy / math.sqrt(sxx * syy)


def _numeric_relations(
    dataset: Dataset, data: Table, column_names: Sequence[str]
) -> list[Relation]:
    numeric = [
        (i, name)
        for i, name in enumerate(column_names)
        if _is_numeric_storage(dataset.metadata.column(name).dtype)
    ]
    relations: list[Relation] = []
    for ai in range(len(numeric)):
        for bi in range(ai + 1, len(numeric)):
            a_index, a_name = numeric[ai]
            b_index, b_name = numeric[bi]
            paired = [
                (float(x), float(y))
                for x, y in zip(data[a_name], data[b_name], strict=True)
                if x is not None and y is not None
            ]
            if len(paired) < 2:
                continue
            corr = _pearson([p[0] for p in paired], [p[1] for p in paired])
            if corr is None:
                continue
            relations.append(
                Relation(a_index=a_index, b_index=b_index, a_name=a_name, b_name=b_name, value=corr)
            )
    return relations


# --- the builder --------------------------------------------------------------


class RepresentationBuilder:
    """Builds level-appropriate representations for a single dataset.

    Configuration (sample size, top-k) is fixed per builder; the per-render input
    is ``(feature, level, render_seed)``.
    """

    def __init__(
        self,
        dataset: Dataset,
        *,
        sample_size: int = DEFAULT_SAMPLE_SIZE,
        top_k: int = DEFAULT_TOP_K,
    ) -> None:
        if sample_size <= 0:
            raise ValueError("sample_size must be positive")
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        self.dataset = dataset
        self.sample_size = sample_size
        self.top_k = top_k

    def _feature_index(self, feature: str) -> int:
        names = self.dataset.metadata.column_names
        if feature not in names:
            raise KeyError(f"unknown feature {feature!r}")
        return names.index(feature)

    def _column_views(self, feature_index: int, spec: LevelSpec) -> tuple[ColumnView, ...]:
        views: list[ColumnView] = []
        for index, col in enumerate(self.dataset.metadata.columns):
            views.append(
                ColumnView(
                    index=index,
                    is_feature=(index == feature_index),
                    dtype=col.dtype,  # storage dtype only; never `logical_type`
                    name=col.name if spec.shows_schema else None,
                    semantic=col.semantic if spec.shows_schema else None,
                )
            )
        return tuple(views)

    def _sample_indices(self, feature: str, render_seed: int) -> list[int]:
        n = self.dataset.metadata.n_rows
        size = min(self.sample_size, n)
        if size >= n:
            return list(range(n))
        seed = derive_seed(render_seed, f"L1:{self.dataset.content_hash}:{feature}")
        rng = random.Random(seed)
        return sorted(rng.sample(range(n), size))

    def _rows(self, data: Table, indices: Sequence[int]) -> tuple[tuple[Any, ...], ...]:
        names = self.dataset.metadata.column_names
        return tuple(tuple(data[name][i] for name in names) for i in indices)

    def build(self, feature: str, level: InfoLevel, *, render_seed: int = 0) -> Representation:
        """Render ``R_level(feature)`` for this dataset (pure + deterministic)."""
        feature_index = self._feature_index(feature)
        spec = LEVEL_SPECS[level]
        columns = self._column_views(feature_index, spec)
        n_rows_total = self.dataset.metadata.n_rows

        rows: tuple[tuple[Any, ...], ...] | None = None
        statistics_out: tuple[ColumnStats, ...] | None = None
        relations_out: tuple[Relation, ...] | None = None
        n_rows_shown: int | None = None

        if spec.shows_rows:
            data = self.dataset.load()
            indices = (
                list(range(n_rows_total))
                if level is InfoLevel.L0
                else self._sample_indices(feature, render_seed)
            )
            rows = self._rows(data, indices)
            n_rows_shown = len(indices)
        elif spec.shows_statistics:
            data = self.dataset.load()
            names = self.dataset.metadata.column_names
            stats: list[ColumnStats] = []
            for index, name in enumerate(names):
                dtype = self.dataset.metadata.column(name).dtype
                col_stats: NumericStats | CategoricalStats = (
                    _numeric_stats(data[name])
                    if _is_numeric_storage(dtype)
                    else _categorical_stats(data[name], self.top_k)
                )
                stats.append(ColumnStats(index=index, name=name, stats=col_stats))
            statistics_out = tuple(stats)
            relations_out = tuple(_numeric_relations(self.dataset, data, names))

        return Representation(
            level=level,
            dataset_id=self.dataset.dataset_id,
            dataset_version=self.dataset.content_hash,
            feature=feature,
            feature_index=feature_index,
            render_seed=render_seed,
            n_rows_total=n_rows_total,
            n_rows_shown=n_rows_shown,
            columns=columns,
            rows=rows,
            statistics=statistics_out,
            relations=relations_out,
        )


def build_representation(
    dataset: Dataset,
    feature: str,
    level: InfoLevel,
    *,
    render_seed: int = 0,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    top_k: int = DEFAULT_TOP_K,
) -> Representation:
    """Convenience wrapper around :class:`RepresentationBuilder`."""
    return RepresentationBuilder(dataset, sample_size=sample_size, top_k=top_k).build(
        feature, level, render_seed=render_seed
    )


# --- deterministic text serialization -----------------------------------------


def _fmt(value: Any) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def _column_label(col: ColumnView) -> str:
    name = col.name if col.name is not None else f"col_{col.index}"
    marker = " *" if col.is_feature else ""
    return f"{name} [{col.dtype}]{marker}"


def _render_text(rep: Representation) -> str:
    spec = rep.spec
    feature_ref = rep.feature if spec.shows_schema else f"col_{rep.feature_index}"
    lines: list[str] = [
        f"level: {rep.level.value} ({spec.label})",
        f"dataset: {rep.dataset_id}@{rep.dataset_version}",
        f"feature_under_decision: {feature_ref}",
        f"rows_total: {rep.n_rows_total}",
    ]

    # Columns / schema.
    lines.append("columns:")
    for col in rep.columns:
        if spec.shows_schema:
            sem = f" — {col.semantic}" if col.semantic else ""
            lines.append(f"  - {_column_label(col)}{sem}")
        else:
            lines.append(f"  - col_{col.index} [{col.dtype}]{' *' if col.is_feature else ''}")

    # Rows (L0/L1).
    if rep.rows is not None:
        lines.append(f"rows_shown: {rep.n_rows_shown}")
        header = [c.name or f"col_{c.index}" for c in rep.columns]
        lines.append("  | " + " | ".join(header) + " |")
        for row in rep.rows:
            lines.append("  | " + " | ".join(_fmt(v) for v in row) + " |")

    # Statistics + relations (L2).
    if rep.statistics is not None:
        lines.append("statistics:")
        for cs in rep.statistics:
            s = cs.stats
            if isinstance(s, NumericStats):
                lines.append(
                    f"  - {cs.name}: count={s.count} missing={s.n_missing} unique={s.n_unique} "
                    f"min={_fmt(s.minimum)} max={_fmt(s.maximum)} mean={_fmt(s.mean)} "
                    f"std={_fmt(s.stdev)} median={_fmt(s.median)} "
                    f"q25={_fmt(s.q25)} q75={_fmt(s.q75)}"
                )
            else:
                top = ", ".join(f"{v}:{c}" for v, c in s.top)
                lines.append(
                    f"  - {cs.name}: count={s.count} missing={s.n_missing} unique={s.n_unique} "
                    f"top=[{top}]"
                )
    if rep.relations is not None and rep.relations:
        lines.append("relations:")
        for rel in rep.relations:
            lines.append(f"  - pearson({rel.a_name}, {rel.b_name}) = {_fmt(rel.value)}")

    return "\n".join(lines)


__all__ = [
    "DEFAULT_SAMPLE_SIZE",
    "DEFAULT_TOP_K",
    "CategoricalStats",
    "ColumnStats",
    "ColumnView",
    "NumericStats",
    "Relation",
    "Representation",
    "RepresentationBuilder",
    "build_representation",
]
