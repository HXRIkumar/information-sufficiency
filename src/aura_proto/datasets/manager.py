"""Dataset manager (M-DATA, Roadmap B1).

A small, dependency-free :class:`Dataset` abstraction plus a registry. A dataset
is uniform metadata (column specs + task target) over a columnar in-memory table,
exposed through a :class:`DataSource` loading interface so the backing store can
vary (Phase 2 ships an in-memory/synthetic source only — no real datasets). Each
dataset carries a content-addressed version via :func:`aura_proto.common.hashing`
so identical content always hashes identically and any change yields a new version.

This module is pure data infrastructure: it loads, validates, and versions
datasets. It contains no research logic, no oracle/scoring, and no agent code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, model_validator

from aura_proto.common.hashing import short_hash
from aura_proto.common.schemas import Arm

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Mapping

# A dataset's data is a columnar map: column name -> ordered values (``None`` = missing).
Table = dict[str, tuple[Any, ...]]

NUMERIC_DTYPES = frozenset({"int", "float"})
KNOWN_DTYPES = frozenset({"int", "float", "str", "bool"})

_FROZEN = ConfigDict(extra="forbid", frozen=True)


class DatasetValidationError(ValueError):
    """Raised when a dataset's data does not satisfy its declared metadata."""


class ColumnSpec(BaseModel):
    """Declared schema for one column.

    ``dtype`` is the *storage* type; ``logical_type`` is the documented logical
    type when it differs (e.g. a numerically-encoded categorical stored as ``int``
    but logically ``"categorical"`` — the substrate for the misleading-name
    DC-conflict cell). ``semantic`` is the human-readable meaning a later L3
    renderer will surface; it is metadata only here.
    """

    model_config = _FROZEN

    name: str
    dtype: str
    logical_type: str | None = None
    semantic: str | None = None

    @model_validator(mode="after")
    def _check_dtype(self) -> ColumnSpec:
        if self.dtype not in KNOWN_DTYPES:
            raise ValueError(f"unknown dtype {self.dtype!r}; known: {sorted(KNOWN_DTYPES)}")
        return self


class DatasetMetadata(BaseModel):
    """Uniform metadata describing a dataset (independent of its row values)."""

    model_config = _FROZEN

    dataset_id: str
    name: str
    arm: Arm
    n_rows: int
    columns: tuple[ColumnSpec, ...]
    domain: str | None = None
    target: str | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> DatasetMetadata:
        if self.n_rows < 0:
            raise ValueError("n_rows must be non-negative")
        names = [c.name for c in self.columns]
        if len(names) != len(set(names)):
            raise ValueError("duplicate column names")
        if self.target is not None and self.target not in names:
            raise ValueError(f"target {self.target!r} is not a declared column")
        return self

    @property
    def column_names(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.columns)

    def column(self, name: str) -> ColumnSpec:
        for c in self.columns:
            if c.name == name:
                return c
        raise KeyError(name)


@runtime_checkable
class DataSource(Protocol):
    """Loading interface for a dataset's row values."""

    def load(self) -> Table: ...


class InMemorySource:
    """A :class:`DataSource` backed by an in-memory columnar table.

    Values are copied defensively on construction and on each :meth:`load` so the
    source is effectively immutable and a loaded table can never mutate the store.
    """

    def __init__(self, data: Mapping[str, Any]) -> None:
        self._data: Table = {name: tuple(values) for name, values in data.items()}

    def load(self) -> Table:
        return {name: tuple(values) for name, values in self._data.items()}


def _value_matches_dtype(value: Any, dtype: str) -> bool:
    if value is None:  # missing is allowed for any dtype
        return True
    if dtype == "bool":
        return isinstance(value, bool)
    if dtype == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if dtype == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if dtype == "str":
        return isinstance(value, str)
    return False


class Dataset:
    """A dataset: uniform metadata over a loadable columnar table.

    The :attr:`content_hash` is the dataset's content-addressed *version*. It is
    computed over the column schema, task target, domain, arm, row count, and the
    data values — but not the human ``name`` or ``dataset_id`` — so two datasets
    with identical content share a version regardless of how they are labelled,
    and any content change produces a new version.
    """

    def __init__(self, metadata: DatasetMetadata, source: DataSource) -> None:
        self.metadata = metadata
        self.source = source
        self._content_hash: str | None = None

    @property
    def dataset_id(self) -> str:
        return self.metadata.dataset_id

    def load(self) -> Table:
        """Return a fresh copy of the dataset's columnar data."""
        return self.source.load()

    @property
    def content_hash(self) -> str:
        """Content-addressed version of this dataset (memoized)."""
        if self._content_hash is None:
            payload = {
                "columns": [c.model_dump(mode="json") for c in self.metadata.columns],
                "target": self.metadata.target,
                "domain": self.metadata.domain,
                "arm": self.metadata.arm.value,
                "n_rows": self.metadata.n_rows,
                "data": {name: list(values) for name, values in self.load().items()},
            }
            self._content_hash = short_hash(payload)
        return self._content_hash

    def validate(self) -> None:
        """Validate the data against the declared metadata.

        Raises:
            DatasetValidationError: on a column-set mismatch, a length mismatch,
                or a value whose type contradicts its column's declared dtype.
        """
        data = self.load()
        declared = set(self.metadata.column_names)
        present = set(data)
        if declared != present:
            missing = declared - present
            extra = present - declared
            raise DatasetValidationError(
                f"column mismatch: missing={sorted(missing)} unexpected={sorted(extra)}"
            )
        for spec in self.metadata.columns:
            values = data[spec.name]
            if len(values) != self.metadata.n_rows:
                raise DatasetValidationError(
                    f"column {spec.name!r} has {len(values)} rows, expected {self.metadata.n_rows}"
                )
            for value in values:
                if not _value_matches_dtype(value, spec.dtype):
                    raise DatasetValidationError(
                        f"column {spec.name!r} value {value!r} is not of dtype {spec.dtype!r}"
                    )

    def missing_counts(self) -> dict[str, int]:
        """Count of missing (``None``) values per column."""
        data = self.load()
        return {name: sum(1 for v in values if v is None) for name, values in data.items()}


class DatasetRegistry:
    """An in-memory registry tracking datasets by id and content version.

    Registration is content-addressed and immutable in spirit: re-registering the
    same id with identical content is idempotent, but re-registering with
    *different* content is rejected — a content change is a new dataset, not an
    edit (consistent with the append-only record discipline of Phase 1).
    """

    def __init__(self) -> None:
        self._datasets: dict[str, Dataset] = {}

    def register(self, dataset: Dataset, *, validate: bool = True) -> str:
        """Register ``dataset``; return its content-version hash."""
        if validate:
            dataset.validate()
        ds_id = dataset.dataset_id
        existing = self._datasets.get(ds_id)
        if existing is not None and existing.content_hash != dataset.content_hash:
            raise DatasetValidationError(
                f"dataset id {ds_id!r} already registered with a different version "
                f"({existing.content_hash} != {dataset.content_hash}); "
                "register under a new id instead of mutating content"
            )
        self._datasets[ds_id] = dataset
        return dataset.content_hash

    def get(self, dataset_id: str) -> Dataset:
        return self._datasets[dataset_id]

    def version_of(self, dataset_id: str) -> str:
        return self._datasets[dataset_id].content_hash

    def list(self) -> list[str]:
        return sorted(self._datasets)

    def __contains__(self, dataset_id: object) -> bool:
        return dataset_id in self._datasets

    def __len__(self) -> int:
        return len(self._datasets)


__all__ = [
    "ColumnSpec",
    "DataSource",
    "Dataset",
    "DatasetMetadata",
    "DatasetRegistry",
    "DatasetValidationError",
    "InMemorySource",
    "Table",
    "KNOWN_DTYPES",
    "NUMERIC_DTYPES",
]
