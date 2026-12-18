"""Synthetic round-trip on the real cell suite (E-5 / U9 / V1) — the proof the
discoverability fix works.

This runs the full oracle on the (now downstream-discoverable) cell suite, so it is
the slowest test in the repo (~30-60s). It demonstrates that the previously-
indeterminate cells are now DETERMINATE and that the oracle's discovered correctness
agrees with the planted truth.

Tree-downstream caveats (logged, not failures):
- the DC-agree transform cell stays indeterminate (monotonic invariance, Q-4B-5);
- the DC-conflict H3 trap (a_prior genuinely wrong) is not realized under trees
  (Q-4B-6) — the oracle still finds the planted one-hot correct.
"""

from __future__ import annotations

import pytest

from aura_proto.common.schemas import Provenance
from aura_proto.datasets.synthetic import generate_cell_suite
from aura_proto.oracle.config import DownstreamConfig, OracleConfig
from aura_proto.oracle.scoring import ScoringOracle
from aura_proto.oracle.verification import (
    agreement_rate,
    synthetic_roundtrip_ok,
    verify_synthetic,
)

# 5 seeds give the paired τ test power; 3 folds keep the run tractable.
_CONFIG = OracleConfig(downstream=DownstreamConfig(n_seeds=5, n_folds=3))


@pytest.fixture(scope="module")
def checks():
    """Run the (expensive) oracle round-trip on the cell suite once for this module."""
    suite = generate_cell_suite(base_seed=0)
    oracle = ScoringOracle(_CONFIG)
    return verify_synthetic(oracle, suite, provenance=Provenance(config_hash="roundtrip"))


def test_roundtrip_passes_and_is_non_vacuous(checks) -> None:
    # Every planted decision is found correct (round-trip integrity, no contradiction).
    assert agreement_rate(checks) == 1.0
    assert all(c.planted_acceptable for c in checks)
    # The verification is non-vacuous: at least one cell is determinate.
    assert synthetic_roundtrip_ok(checks)


def test_previously_indeterminate_cells_are_now_determinate(checks) -> None:
    by_feature = {c.feature: c for c in checks}
    # PD-agree (numeric) and DC-conflict (one-hot) now genuinely discriminate.
    assert by_feature["temperature_c"].determinate is True
    assert by_feature["temperature_c"].planted_label == "numeric"
    assert by_feature["temperature_c"].planted_acceptable is True

    assert by_feature["region_code"].determinate is True
    assert by_feature["region_code"].planted_label == "one_hot"
    assert by_feature["region_code"].planted_acceptable is True

    # At least two cells flipped indeterminate → determinate (the real proof).
    assert sum(1 for c in by_feature.values() if c.determinate) >= 2


def test_transform_cell_is_acceptable_but_indeterminate_under_trees(checks) -> None:
    # Documented caveat: tree models are invariant to monotonic transforms, so the
    # DC-agree transform cell cannot be made determinate (Q-4B-5). The planted
    # decision is still (trivially) acceptable, so it is excluded, not a failure.
    income = next(c for c in checks if c.feature == "income_usd")
    assert income.planted_label == "log"
    assert income.planted_acceptable is True
    assert income.determinate is False
