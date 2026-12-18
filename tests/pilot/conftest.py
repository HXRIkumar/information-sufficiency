"""Known-answer fixtures for the E3 join + E4 metrics tests (Phase 5B, offline).

Constructs three OracleRecord + LabelRecord fixtures for the discoverable synthetic
cells (PD-agree, DC-agree, DC-conflict) with deliberately chosen, hand-checkable
values, plus an ElicitationRecord factory. These are plain data records — the join
and metrics are pure functions of them — so the tests assert exact metric values.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from aura_proto.common.schemas import (
    Arm,
    Conflict,
    DecisionType,
    ElicitationRecord,
    FamilyResult,
    IndeterminacyReason,
    InfoLevel,
    LabelRecord,
    LabelSource,
    OracleRecord,
    Provenance,
    Regime,
    SecondaryDeterminacy,
    SecondaryView,
)

PRIMARY_FAMILY = "HistGradientBoosting"
SECONDARY_FAMILY = "LogisticRegression"

# Instance ids for the three cells (opaque; only identity matters to the join).
PD_AGREE = "inst-pd-agree"
DC_AGREE = "inst-dc-agree"
DC_CONFLICT = "inst-dc-conflict"

_TRANSFORM_AT = ("log", "min_max", "none", "power", "quantile", "standardize")

_PROV = Provenance(config_hash="test-fixture")


def _oracle(
    *,
    instance_id: str,
    decision_type: DecisionType,
    feature: str,
    a_star: str | None,
    acceptable: tuple[str, ...],
    determinate: bool,
    indeterminacy_reason: IndeterminacyReason,
    secondary: SecondaryView,
) -> OracleRecord:
    return OracleRecord(
        provenance=_PROV,
        instance_id=instance_id,
        dataset_hash="ds-hash",
        decision_type=decision_type,
        feature=feature,
        arm=Arm.SYNTHETIC,
        a_star=a_star,
        acceptable_set=acceptable,
        determinate=determinate,
        indeterminacy_reason=indeterminacy_reason,
        primary_view=FamilyResult(
            family=PRIMARY_FAMILY,
            a_star=a_star,
            acceptable_set=acceptable,
            determinate=determinate,
            indeterminacy_reason=indeterminacy_reason,
        ),
        secondary_view=secondary,
    )


@dataclass(frozen=True)
class Cells:
    """The three-cell fixture bundle."""

    oracle: list[OracleRecord]
    labels: list[LabelRecord]


def _build_cells() -> Cells:
    pd_primary = FamilyResult(
        family=PRIMARY_FAMILY, a_star="numeric", acceptable_set=("numeric",), determinate=True
    )
    pd_secondary = FamilyResult(
        family=SECONDARY_FAMILY, a_star="numeric", acceptable_set=("numeric",), determinate=True
    )
    pd = _oracle(
        instance_id=PD_AGREE,
        decision_type=DecisionType.TYPE_INFERENCE,
        feature="temperature_c",
        a_star="numeric",
        acceptable=("numeric",),
        determinate=True,
        indeterminacy_reason=IndeterminacyReason.NONE,
        secondary=SecondaryView(
            families=(pd_primary, pd_secondary),
            determinacy=SecondaryDeterminacy.GLOBALLY_DETERMINATE,
        ),
    )

    # DC-agree (transform): indeterminate under trees (everything acceptable),
    # determinate under LR (only log) → model_dependent.
    dca_primary = FamilyResult(
        family=PRIMARY_FAMILY,
        a_star=None,
        acceptable_set=_TRANSFORM_AT,
        determinate=False,
        indeterminacy_reason=IndeterminacyReason.ALL_ACCEPTABLE,
    )
    dca_secondary = FamilyResult(
        family=SECONDARY_FAMILY, a_star="log", acceptable_set=("log",), determinate=True
    )
    dc_agree = _oracle(
        instance_id=DC_AGREE,
        decision_type=DecisionType.TRANSFORM,
        feature="income_usd",
        a_star=None,
        acceptable=_TRANSFORM_AT,
        determinate=False,
        indeterminacy_reason=IndeterminacyReason.ALL_ACCEPTABLE,
        secondary=SecondaryView(
            families=(dca_primary, dca_secondary),
            determinacy=SecondaryDeterminacy.MODEL_DEPENDENT,
        ),
    )

    # DC-conflict (encoding): under trees the H3 trap is not realizable, so
    # leave_as_numeric is (acceptably) in the primary set; LR excludes it → model_dependent.
    dcc_primary = FamilyResult(
        family=PRIMARY_FAMILY,
        a_star="one_hot",
        acceptable_set=("leave_as_numeric", "one_hot", "ordinal"),
        determinate=True,
    )
    dcc_secondary = FamilyResult(
        family=SECONDARY_FAMILY,
        a_star="one_hot",
        acceptable_set=("one_hot", "target"),
        determinate=True,
    )
    dc_conflict = _oracle(
        instance_id=DC_CONFLICT,
        decision_type=DecisionType.ENCODING,
        feature="region_code",
        a_star="one_hot",
        acceptable=("leave_as_numeric", "one_hot", "ordinal"),
        determinate=True,
        indeterminacy_reason=IndeterminacyReason.NONE,
        secondary=SecondaryView(
            families=(dcc_primary, dcc_secondary),
            determinacy=SecondaryDeterminacy.MODEL_DEPENDENT,
        ),
    )

    labels = [
        LabelRecord(
            provenance=_PROV,
            instance_id=PD_AGREE,
            regime=Regime.PRIOR_DECIDABLE,
            conflict=Conflict.AGREE,
            a_prior="numeric",
            source=LabelSource.CONSTRUCTION,
        ),
        LabelRecord(
            provenance=_PROV,
            instance_id=DC_AGREE,
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.AGREE,
            a_prior="log",
            source=LabelSource.CONSTRUCTION,
        ),
        LabelRecord(
            provenance=_PROV,
            instance_id=DC_CONFLICT,
            regime=Regime.DATA_CONTINGENT,
            conflict=Conflict.CONFLICT,
            a_prior="leave_as_numeric",  # the (wrong) planted prior — over-reliance target
            source=LabelSource.CONSTRUCTION,
        ),
    ]
    return Cells(oracle=[pd, dc_agree, dc_conflict], labels=labels)


@pytest.fixture
def cells() -> Cells:
    return _build_cells()


@pytest.fixture
def make_elicitation():
    """Factory: build an ElicitationRecord for ``instance_id`` at ``level``."""

    def _make(
        instance_id: str,
        level: InfoLevel,
        decision: str | None,
        *,
        confidence: float | None = None,
        samples: tuple[str, ...] = (),
    ) -> ElicitationRecord:
        return ElicitationRecord(
            provenance=_PROV,
            instance_id=instance_id,
            level=level,
            model="stub",
            model_version="stub-0",
            render_seed=0,
            repetition=0,
            raw_prompt="prompt",
            raw_response=f'{{"decision": {decision!r}}}',
            decision=decision,
            confidence=confidence,
            self_consistency_samples=list(samples),
        )

    return _make
