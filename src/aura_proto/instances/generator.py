"""Decision instance generator (M-INST, Roadmap C2).

Deterministically enumerates admissible decision instances ``d = (decision_type,
feature, dataset)`` and emits an :class:`~aura_proto.common.schemas.InstanceRecord`
for each, with a stable content-addressed id. It integrates the three Phase 2
pieces:

- the **Dataset Manager** — features, dtypes, and target drive each feature's
  :class:`~aura_proto.instances.decisions.FeatureContext`;
- the **Decision Registry** — admissibility filtering and the ``|A_t| < 2``
  non-comparative marking;
- the **Synthetic Generator** — planted regime/conflict/known-correct labels are
  carried through (where present) as a separate
  :class:`~aura_proto.common.schemas.PlantedTruthRecord` keyed by ``instance_id``.

Enumeration is a deterministic function of its inputs: the same dataset (same
content hash) and the same candidate set always yield identical instances and ids.
There is no randomness here, so no seed stream is drawn; the only seed dependence
is upstream, in how the dataset itself was generated.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aura_proto.common.hashing import short_hash
from aura_proto.common.schemas import (
    DecisionType,
    InstanceRecord,
    PlantedTruthRecord,
    Provenance,
)
from aura_proto.datasets.manager import NUMERIC_DTYPES, Dataset
from aura_proto.instances.decisions import (
    ALL_DECISION_TYPES,
    FeatureContext,
    admissible_decisions,
    applies_to_feature,
    is_comparative,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Iterable, Sequence

    from aura_proto.datasets.synthetic import PlantedCell


@dataclass(frozen=True)
class GeneratedInstance:
    """One enumerated instance: its record, planted truth (if any), and admissibility."""

    instance: InstanceRecord
    admissible: tuple[str, ...]
    comparative: bool
    planted: PlantedTruthRecord | None = None


def feature_context(dataset: Dataset, feature: str) -> FeatureContext:
    """Build the applicability context for ``feature`` from the dataset."""
    spec = dataset.metadata.column(feature)
    values = dataset.load()[feature]
    is_categorical = spec.logical_type == "categorical" or spec.dtype not in NUMERIC_DTYPES
    is_numeric = spec.dtype in NUMERIC_DTYPES and not is_categorical
    present = [v for v in values if v is not None]
    all_positive: bool | None = None
    if is_numeric and present:
        all_positive = all(v > 0 for v in present)
    has_target = dataset.metadata.target is not None and dataset.metadata.target != feature
    return FeatureContext(
        feature=feature,
        dtype=spec.dtype,
        is_numeric=is_numeric,
        is_categorical=is_categorical,
        has_missing=any(v is None for v in values),
        has_target=has_target,
        all_positive=all_positive,
    )


def instance_id(decision_type: DecisionType, feature: str, dataset: Dataset) -> str:
    """Stable content-addressed id for ``d = (decision_type, feature, dataset)``.

    Keyed by the dataset's content version, so the same dataset content yields the
    same id and a changed dataset yields a new one.
    """
    return short_hash(
        {
            "decision_type": decision_type.value,
            "feature": feature,
            "dataset_id": dataset.dataset_id,
            "dataset_version": dataset.content_hash,
        }
    )


def _candidate_pairs(
    dataset: Dataset,
    planted: Sequence[PlantedCell],
    extra_candidates: Sequence[tuple[DecisionType, str]],
    decision_types: Sequence[DecisionType] | None,
) -> list[tuple[DecisionType, str]]:
    pairs: set[tuple[DecisionType, str]] = set()
    pairs.update((cell.decision_type, cell.feature) for cell in planted)
    pairs.update(extra_candidates)
    if not pairs:
        # No explicit candidates: enumerate the full applicable cross-product.
        types = tuple(decision_types) if decision_types is not None else ALL_DECISION_TYPES
        for feature in dataset.metadata.column_names:
            for decision_type in types:
                if applies_to_feature(decision_type, feature_context(dataset, feature)):
                    pairs.add((decision_type, feature))
    # Deterministic order: by decision type value, then feature.
    return sorted(pairs, key=lambda p: (p[0].value, p[1]))


def enumerate_instances(
    dataset: Dataset,
    *,
    provenance: Provenance,
    planted: Sequence[PlantedCell] = (),
    extra_candidates: Iterable[tuple[DecisionType, str]] = (),
    decision_types: Sequence[DecisionType] | None = None,
) -> list[GeneratedInstance]:
    """Enumerate admissible decision instances for ``dataset``.

    Candidate ``(decision_type, feature)`` pairs come from ``planted`` and
    ``extra_candidates``; if both are empty, every applicable pair over
    ``decision_types`` (or all five types) is enumerated. Each candidate yields a
    :class:`GeneratedInstance`; non-comparative instances (``|A_t| < 2`` after
    applicability filtering) are emitted but flagged ``comparative=False``.

    Raises:
        KeyError: if a candidate references a feature absent from the dataset.
    """
    extra = tuple(extra_candidates)
    planted_index = {(cell.feature, cell.decision_type): cell for cell in planted}
    results: list[GeneratedInstance] = []
    for decision_type, feature in _candidate_pairs(dataset, planted, extra, decision_types):
        if feature not in dataset.metadata.column_names:
            raise KeyError(f"candidate references unknown feature {feature!r}")
        ctx = feature_context(dataset, feature)
        admissible = admissible_decisions(decision_type, ctx)
        iid = instance_id(decision_type, feature, dataset)
        record = InstanceRecord(
            provenance=provenance,
            instance_id=iid,
            arm=dataset.metadata.arm,
            decision_type=decision_type,
            feature=feature,
            dataset_id=dataset.dataset_id,
            domain=dataset.metadata.domain,
        )
        planted_record: PlantedTruthRecord | None = None
        cell = planted_index.get((feature, decision_type))
        if cell is not None:
            planted_record = PlantedTruthRecord(
                provenance=provenance,
                instance_id=iid,
                dataset_id=dataset.dataset_id,
                feature=feature,
                decision_type=decision_type,
                planted=cell.truth,
            )
        results.append(
            GeneratedInstance(
                instance=record,
                admissible=admissible,
                comparative=is_comparative(admissible),
                planted=planted_record,
            )
        )
    return results


__all__ = [
    "GeneratedInstance",
    "enumerate_instances",
    "feature_context",
    "instance_id",
]
