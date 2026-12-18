"""Perturbation / memorization-probe transforms (M-DATA variants, Roadmap B2).

Infrastructure for the later memorization probe (Methodology v1 sec.9): produce a
*semantics-preserving* variant of a dataset by renaming columns and transforming
values while leaving decision-relevant structure intact, then verify that the
structure really was preserved. Real-data application is deferred (Phase 2 has no
real datasets); these transforms apply to synthetic/fixture data only.

The :func:`semantics_preserved` check compares the *structure* of two datasets
(dtype, missingness pattern, categorical grouping, numeric rank-order). It is a
structural-equivalence test, not a correctness oracle: it never scores decisions
or asks which decision is right.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from aura_proto.datasets.manager import (
    NUMERIC_DTYPES,
    ColumnSpec,
    Dataset,
    DatasetMetadata,
    InMemorySource,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Mapping, Sequence

    from aura_proto.datasets.manager import Table


@dataclass(frozen=True)
class PerturbationResult:
    """A perturbed dataset plus the original→new column-name correspondence."""

    dataset: Dataset
    column_map: dict[str, str]


@dataclass(frozen=True)
class SemanticsCheck:
    """Outcome of :func:`semantics_preserved`: a verdict plus any reasons."""

    preserved: bool
    reasons: tuple[str, ...] = ()


def _is_categorical(spec: ColumnSpec) -> bool:
    if spec.logical_type == "categorical":
        return True
    return spec.dtype not in NUMERIC_DTYPES


def _dense_ranks(values: Sequence[Any]) -> tuple[int | None, ...]:
    """Dense rank of each value; ``None`` for missing. Ties share a rank.

    Rank-order is the invariant a monotonic value transform must preserve.
    """
    present = sorted({v for v in values if v is not None})
    rank = {v: i for i, v in enumerate(present)}
    return tuple(None if v is None else rank[v] for v in values)


def _partition(values: Sequence[Any]) -> frozenset[frozenset[int]]:
    """Partition of row indices into equal-value groups (missing forms its own group)."""
    groups: dict[Any, list[int]] = {}
    for i, v in enumerate(values):
        groups.setdefault(("__missing__" if v is None else ("v", v)), []).append(i)
    return frozenset(frozenset(idxs) for idxs in groups.values())


def _missing_mask(values: Sequence[Any]) -> tuple[bool, ...]:
    return tuple(v is None for v in values)


class Perturbation(ABC):
    """A semantics-preserving transform from one dataset to a variant."""

    label = "perturbed"

    @abstractmethod
    def _transform(
        self, metadata: DatasetMetadata, data: Table
    ) -> tuple[DatasetMetadata, Table, dict[str, str]]:
        """Return new ``(metadata, data, column_map)``; ``column_map`` is old→new names."""

    def apply(self, dataset: Dataset, *, new_id: str | None = None) -> PerturbationResult:
        """Apply the transform, returning a new :class:`Dataset` variant."""
        metadata, data, column_map = self._transform(dataset.metadata, dataset.load())
        target_id = new_id if new_id is not None else f"{dataset.dataset_id}::{self.label}"
        metadata = metadata.model_copy(update={"dataset_id": target_id})
        return PerturbationResult(Dataset(metadata, InMemorySource(data)), column_map)


class RenameColumns(Perturbation):
    """Rename columns (and the target) via a 1:1 mapping; values untouched."""

    label = "rename"

    def __init__(self, mapping: Mapping[str, str]) -> None:
        if len(set(mapping.values())) != len(mapping):
            raise ValueError("rename mapping must be injective (no two columns share a new name)")
        self.mapping = dict(mapping)

    def _rename(self, name: str) -> str:
        return self.mapping.get(name, name)

    def _transform(
        self, metadata: DatasetMetadata, data: Table
    ) -> tuple[DatasetMetadata, Table, dict[str, str]]:
        unknown = set(self.mapping) - set(metadata.column_names)
        if unknown:
            raise ValueError(f"rename targets unknown columns: {sorted(unknown)}")
        new_columns = tuple(
            c.model_copy(update={"name": self._rename(c.name)}) for c in metadata.columns
        )
        new_target = self._rename(metadata.target) if metadata.target is not None else None
        new_meta = metadata.model_copy(update={"columns": new_columns, "target": new_target})
        new_data = {self._rename(name): values for name, values in data.items()}
        column_map = {name: self._rename(name) for name in metadata.column_names}
        return new_meta, new_data, column_map


class MonotonicValueTransform(Perturbation):
    """Apply a strictly increasing affine map ``v -> scale*v + shift`` to numeric columns.

    ``scale`` must be positive so rank-order (the decision-relevant structure for
    numeric columns) is preserved; missing values stay missing.
    """

    label = "affine"

    def __init__(self, transforms: Mapping[str, tuple[float, float]]) -> None:
        for col, (scale, _shift) in transforms.items():
            if scale <= 0:
                raise ValueError(f"scale for {col!r} must be positive to preserve rank-order")
        self.transforms = dict(transforms)

    def _transform(
        self, metadata: DatasetMetadata, data: Table
    ) -> tuple[DatasetMetadata, Table, dict[str, str]]:
        new_data: Table = {}
        for name, values in data.items():
            if name in self.transforms:
                spec = metadata.column(name)
                if spec.dtype not in NUMERIC_DTYPES:
                    raise ValueError(
                        f"affine transform requires a numeric column, got {name!r} ({spec.dtype})"
                    )
                scale, shift = self.transforms[name]
                new_data[name] = tuple(None if v is None else (scale * v + shift) for v in values)
            else:
                new_data[name] = values
        column_map = {name: name for name in metadata.column_names}
        return metadata, new_data, column_map


class RelabelCategories(Perturbation):
    """Bijectively relabel categorical values, preserving the row grouping."""

    label = "relabel"

    def __init__(self, mappings: Mapping[str, Mapping[Any, Any]]) -> None:
        for col, mapping in mappings.items():
            if len(set(mapping.values())) != len(mapping):
                raise ValueError(f"relabel mapping for {col!r} must be bijective")
        self.mappings = {col: dict(mapping) for col, mapping in mappings.items()}

    def _transform(
        self, metadata: DatasetMetadata, data: Table
    ) -> tuple[DatasetMetadata, Table, dict[str, str]]:
        new_data: Table = {}
        for name, values in data.items():
            if name in self.mappings:
                mapping = self.mappings[name]
                unknown = {v for v in values if v is not None and v not in mapping}
                if unknown:
                    raise ValueError(
                        f"relabel mapping for {name!r} is missing values: {sorted(unknown)}"
                    )
                new_data[name] = tuple(None if v is None else mapping[v] for v in values)
            else:
                new_data[name] = values
        column_map = {name: name for name in metadata.column_names}
        return metadata, new_data, column_map


class Compose(Perturbation):
    """Apply several perturbations in order, composing their column maps."""

    label = "perturbed"

    def __init__(self, steps: Sequence[Perturbation]) -> None:
        self.steps = list(steps)

    def apply(self, dataset: Dataset, *, new_id: str | None = None) -> PerturbationResult:
        column_map = {name: name for name in dataset.metadata.column_names}
        current = dataset
        for step in self.steps:
            result = step.apply(current)
            column_map = {orig: result.column_map.get(cur, cur) for orig, cur in column_map.items()}
            current = result.dataset
        target_id = new_id if new_id is not None else f"{dataset.dataset_id}::{self.label}"
        metadata = current.metadata.model_copy(update={"dataset_id": target_id})
        return PerturbationResult(Dataset(metadata, InMemorySource(current.load())), column_map)

    def _transform(
        self, metadata: DatasetMetadata, data: Table
    ) -> tuple[DatasetMetadata, Table, dict[str, str]]:  # pragma: no cover - apply is overridden
        raise NotImplementedError


def semantics_preserved(original: Dataset, result: PerturbationResult) -> SemanticsCheck:
    """Check that ``result`` preserves the decision-relevant structure of ``original``.

    Aligns columns via ``result.column_map`` and verifies, per column, that the
    dtype/logical-type, the missingness pattern, and either the categorical row
    grouping (categorical columns) or the numeric rank-order (numeric columns) are
    unchanged. Purely structural — no decision is applied or scored.
    """
    reasons: list[str] = []
    perturbed = result.dataset
    orig_data = original.load()
    new_data = perturbed.load()

    if original.metadata.n_rows != perturbed.metadata.n_rows:
        reasons.append(
            f"row count changed: {original.metadata.n_rows} -> {perturbed.metadata.n_rows}"
        )

    column_map = result.column_map
    mapped = set(column_map)
    declared = set(original.metadata.column_names)
    if mapped != declared:
        reasons.append(f"column map does not cover all columns: {sorted(declared ^ mapped)}")

    for orig_name in sorted(declared & mapped):
        new_name = column_map[orig_name]
        if new_name not in new_data:
            reasons.append(f"column {orig_name!r} -> {new_name!r} missing from perturbed dataset")
            continue
        orig_spec = original.metadata.column(orig_name)
        new_spec = perturbed.metadata.column(new_name)
        if orig_spec.dtype != new_spec.dtype:
            reasons.append(f"{orig_name!r}: dtype changed {orig_spec.dtype} -> {new_spec.dtype}")
        if orig_spec.logical_type != new_spec.logical_type:
            reasons.append(
                f"{orig_name!r}: logical_type changed "
                f"{orig_spec.logical_type} -> {new_spec.logical_type}"
            )
        ovals, nvals = orig_data[orig_name], new_data[new_name]
        if _missing_mask(ovals) != _missing_mask(nvals):
            reasons.append(f"{orig_name!r}: missingness pattern changed")
        if _is_categorical(orig_spec):
            if _partition(ovals) != _partition(nvals):
                reasons.append(f"{orig_name!r}: categorical grouping changed")
        elif _dense_ranks(ovals) != _dense_ranks(nvals):
            reasons.append(f"{orig_name!r}: numeric rank-order changed")

    return SemanticsCheck(preserved=not reasons, reasons=tuple(reasons))


__all__ = [
    "Compose",
    "MonotonicValueTransform",
    "Perturbation",
    "PerturbationResult",
    "RelabelCategories",
    "RenameColumns",
    "SemanticsCheck",
    "semantics_preserved",
]
