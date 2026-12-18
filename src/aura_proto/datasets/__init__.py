"""Dataset manager, perturbation transforms, and synthetic generator (Roadmap Phase B).

Public API:

- Dataset abstraction & registry (B1): :class:`Dataset`, :class:`DatasetMetadata`,
  :class:`ColumnSpec`, :class:`DataSource`, :class:`InMemorySource`,
  :class:`DatasetRegistry`, :class:`DatasetValidationError`.
- Semantics-preserving perturbations (B2): :class:`Perturbation` and concrete
  transforms, :func:`semantics_preserved`.
- Synthetic generator + cells (B3/B4): :class:`SyntheticGenerator`,
  :class:`GeneratorSpec`, :class:`ColumnPlan`, :func:`generate_cell_suite`,
  :class:`SyntheticDataset`, :class:`PlantedCell`.
"""

from __future__ import annotations

from .manager import (
    ColumnSpec,
    Dataset,
    DatasetMetadata,
    DatasetRegistry,
    DatasetValidationError,
    DataSource,
    InMemorySource,
    Table,
)
from .perturb import (
    Compose,
    MonotonicValueTransform,
    Perturbation,
    PerturbationResult,
    RelabelCategories,
    RenameColumns,
    SemanticsCheck,
    semantics_preserved,
)
from .synthetic import (
    ColumnKind,
    ColumnPlan,
    GeneratorSpec,
    PlantedCell,
    SyntheticDataset,
    SyntheticGenerator,
    cell_suite_spec,
    generate_cell_suite,
)

__all__ = [
    "ColumnKind",
    "ColumnPlan",
    "ColumnSpec",
    "Compose",
    "DataSource",
    "Dataset",
    "DatasetMetadata",
    "DatasetRegistry",
    "DatasetValidationError",
    "GeneratorSpec",
    "InMemorySource",
    "MonotonicValueTransform",
    "Perturbation",
    "PerturbationResult",
    "PlantedCell",
    "RelabelCategories",
    "RenameColumns",
    "SemanticsCheck",
    "SyntheticDataset",
    "SyntheticGenerator",
    "Table",
    "cell_suite_spec",
    "generate_cell_suite",
    "semantics_preserved",
]
