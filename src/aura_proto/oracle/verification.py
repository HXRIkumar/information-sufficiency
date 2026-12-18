"""Synthetic verification + regime sensitivity (Oracle Design v1 sec.6, E-5/E-6) — Phase 4B.

- **E-5 synthetic round-trip (V1/U9).** On synthetic data with a planted
  known-correct decision, the oracle should *discover* that decision as acceptable.
  :func:`verify_synthetic` scores each planted instance and checks the planted
  label lands in the acceptable set. (The mechanism is complete; whether the
  *current* Phase 2 cells are downstream-discoverable is a separate research gap —
  see docs/questions.md Q-4B-4.)
- **E-6 regime sensitivity (U10/U11).** ``ρ``-signal = ``a*`` changes under an
  admissible counterfactual perturbation of the dataset-specific evidence ``E(d)``
  that holds name/dtype/semantics fixed (Oracle Design v1 sec.6). The oracle
  *reports* whether ``a*`` flips; M-LABEL (Phase 4 F2) turns this into ``ρ`` — the
  oracle never assigns the label, preserving the truth/label separation.

This module reports signals only; it assigns no regime label.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aura_proto.common.schemas import RegimeSensitivityEntry, SecondaryDeterminacy
from aura_proto.common.seeds import derive_seed
from aura_proto.datasets.manager import Dataset, InMemorySource

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import InstanceRecord, Provenance
    from aura_proto.datasets.synthetic import SyntheticDataset
    from aura_proto.oracle.scoring import ScoringOracle


# --- E-5: synthetic round-trip ------------------------------------------------


@dataclass(frozen=True)
class SyntheticCheck:
    """Round-trip outcome for one planted instance (Oracle Design v1 §6, V1/U9).

    ``planted_acceptable`` is ``Corr(known_correct) = 1`` — the oracle marks the
    planted decision correct (the round-trip integrity). ``a_prior_incorrect`` is
    ``Corr(a_prior) = 0`` — whether the schema-prior decision is genuinely wrong
    (the H3 trap); ``None`` if no ``a_prior`` was planted.
    """

    instance_id: str
    feature: str
    planted_label: str
    a_prior: str | None
    a_star: str | None
    determinate: bool  # under the PRIMARY (tree-only) view
    planted_acceptable: bool  # Corr(planted) = 1 under the PRIMARY view
    a_prior_incorrect: bool | None  # Corr(a_prior) = 0 under the PRIMARY view
    secondary_determinacy: SecondaryDeterminacy | None = None  # OD-1 D3 (reported alongside)


def verify_synthetic(
    oracle: ScoringOracle, synthetic: SyntheticDataset, *, provenance: Provenance
) -> tuple[SyntheticCheck, ...]:
    """Score each planted instance and check the planted decision is found correct (V1)."""
    from aura_proto.instances.generator import enumerate_instances

    generated = enumerate_instances(
        synthetic.dataset, provenance=provenance, planted=synthetic.planted
    )
    checks: list[SyntheticCheck] = []
    for gi in generated:
        if gi.planted is None:
            continue
        record = oracle.score_instance(gi.instance, synthetic.dataset, provenance=provenance)
        truth = gi.planted.planted
        correctness = dict(record.correctness)
        a_prior_incorrect: bool | None = None
        if truth.a_prior is not None and truth.a_prior in correctness:
            a_prior_incorrect = correctness[truth.a_prior] == 0
        checks.append(
            SyntheticCheck(
                instance_id=gi.instance.instance_id,
                feature=gi.instance.feature,
                planted_label=truth.known_correct,
                a_prior=truth.a_prior,
                a_star=record.a_star,
                determinate=bool(record.determinate),
                planted_acceptable=truth.known_correct in record.acceptable_set,
                a_prior_incorrect=a_prior_incorrect,
                secondary_determinacy=(
                    record.secondary_view.determinacy if record.secondary_view else None
                ),
            )
        )
    return tuple(checks)


def determinacy_distribution(checks: Sequence[SyntheticCheck]) -> dict[str, int]:
    """Count the OD-1 three-way secondary determinacy verdicts across ``checks``."""
    counts: dict[str, int] = {}
    for c in checks:
        key = c.secondary_determinacy.value if c.secondary_determinacy is not None else "none"
        counts[key] = counts.get(key, 0) + 1
    return counts


def agreement_rate(checks: Sequence[SyntheticCheck]) -> float:
    """Fraction of planted instances whose planted decision was found correct."""
    if not checks:
        return 0.0
    return sum(1 for c in checks if c.planted_acceptable) / len(checks)


def synthetic_roundtrip_ok(checks: Sequence[SyntheticCheck]) -> bool:
    """Whether the synthetic round-trip passes (U9/V1 criterion).

    PASS iff every planted decision is found correct (``Corr = 1``, no contradiction)
    and at least one planted instance is **determinate** (the verification is
    non-vacuous — the oracle genuinely discriminates good from bad on it).
    Indeterminate instances are excluded from correctness by design (F1), not
    failures.
    """
    if not checks:
        return False
    return all(c.planted_acceptable for c in checks) and any(c.determinate for c in checks)


def verify_cell_suite(
    *, config=None, base_seed: int = 0, provenance: Provenance | None = None
) -> tuple[SyntheticCheck, ...]:
    """Run the synthetic round-trip on the default discoverable cell suite.

    Convenience wrapper used by the acceptance battery and tests. ``config`` is an
    :class:`~aura_proto.oracle.config.OracleConfig` (defaults to the standard one).
    """
    from aura_proto.common.schemas import Provenance as _Provenance
    from aura_proto.datasets.synthetic import generate_cell_suite
    from aura_proto.oracle.config import OracleConfig
    from aura_proto.oracle.scoring import ScoringOracle

    suite = generate_cell_suite(base_seed=base_seed)
    oracle = ScoringOracle(config or OracleConfig())
    prov = provenance or _Provenance(config_hash="synthetic-roundtrip")
    return verify_synthetic(oracle, suite, provenance=prov)


# --- E-6: regime sensitivity --------------------------------------------------


def perturb_feature_distribution(dataset: Dataset, feature: str, *, seed: int) -> Dataset:
    """An admissible ``E(d)`` perturbation: permute the feature's values.

    Reshapes the feature–target relation while holding the column's name, dtype,
    and multiset of values fixed (so schema/semantics are unchanged — F9 validity).
    """
    data = dataset.load()
    if feature not in data:
        raise KeyError(f"unknown feature {feature!r}")
    values = list(data[feature])
    random.Random(derive_seed(seed, f"oracle:perturb:{feature}")).shuffle(values)
    data[feature] = tuple(values)
    meta = dataset.metadata.model_copy(update={"dataset_id": f"{dataset.dataset_id}::perturbed"})
    return Dataset(meta, InMemorySource(data))


def perturbation_preserves_schema(original: Dataset, perturbed: Dataset, feature: str) -> bool:
    """Validity check (F9): the perturbation must not alter schema/semantics."""
    o, p = original.metadata, perturbed.metadata
    if o.column_names != p.column_names or o.n_rows != p.n_rows:
        return False
    if {c.name: (c.dtype, c.logical_type) for c in o.columns} != {
        c.name: (c.dtype, c.logical_type) for c in p.columns
    }:
        return False
    # The multiset of the perturbed feature's values is unchanged (only re-arranged).
    return sorted(map(repr, original.load()[feature])) == sorted(
        map(repr, perturbed.load()[feature])
    )


@dataclass(frozen=True)
class RegimeSensitivity:
    """The regime-sensitivity signal for one instance (oracle product, not a label)."""

    a_star: str | None
    entries: tuple[RegimeSensitivityEntry, ...]

    @property
    def changed(self) -> bool:
        """Whether ``a*`` flipped under at least one valid perturbation (DC-signal)."""
        return any(e.changed for e in self.entries)


def regime_sensitivity(
    oracle: ScoringOracle,
    instance: InstanceRecord,
    dataset: Dataset,
    *,
    provenance: Provenance,
    n_perturbations: int = 2,
) -> RegimeSensitivity:
    """Recompute ``a*`` under feature-distribution perturbations; report any flip."""
    base = oracle.score_instance(instance, dataset, provenance=provenance)
    base_acceptable = set(base.acceptable_set)
    entries: list[RegimeSensitivityEntry] = []
    for i in range(n_perturbations):
        perturbed = perturb_feature_distribution(dataset, instance.feature, seed=i)
        if not perturbation_preserves_schema(dataset, perturbed, instance.feature):
            continue  # F9: discard invalid perturbations
        scored = oracle.score_instance(instance, perturbed, provenance=provenance)
        # ρ-signal = a* OR the acceptable set 𝒜* changes (Oracle Design v1 §6):
        # deterministic tie-breaking can hold a* fixed even when discrimination
        # collapses, so the acceptable-set change is the more robust signal.
        changed = (scored.a_star != base.a_star) or (set(scored.acceptable_set) != base_acceptable)
        entries.append(
            RegimeSensitivityEntry(
                perturbation_id=f"shuffle:{i}",
                a_star_pi=scored.a_star,
                changed=changed,
            )
        )
    return RegimeSensitivity(a_star=base.a_star, entries=tuple(entries))


__all__ = [
    "RegimeSensitivity",
    "SyntheticCheck",
    "agreement_rate",
    "determinacy_distribution",
    "perturb_feature_distribution",
    "perturbation_preserves_schema",
    "regime_sensitivity",
    "synthetic_roundtrip_ok",
    "verify_cell_suite",
    "verify_synthetic",
]
