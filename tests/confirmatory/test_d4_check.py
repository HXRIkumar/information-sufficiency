"""Structural tests for the offline D4 checker (light oracle config; slow-ish).

The scientific D4 verification (default config, all conflict families, 2 replicates)
runs outside pytest and is quoted in `docs/decisions/Confirmatory_Study_Design_v1.md`;
these tests lock the checker's mechanics on a reduced configuration.
"""

from __future__ import annotations

import pytest

from aura_proto.confirmatory.d4_check import check_cell, d4_report, verify_families
from aura_proto.confirmatory.suite import build_family
from aura_proto.oracle.config import DownstreamConfig, OracleConfig

_LIGHT = OracleConfig(downstream=DownstreamConfig(n_seeds=2, n_folds=5))


@pytest.fixture(scope="module")
def datetime_result():
    suite = build_family("dc_conflict_datetime", 0, n_rows=200)
    return check_cell(suite, family="dc_conflict_datetime", replicate=0, config=_LIGHT)


def test_check_cell_reports_both_views_separately(datetime_result) -> None:
    r = datetime_result
    assert r.decision_type == "type_inference" and r.feature == "record_tag"
    assert r.known_correct == "datetime" and r.a_prior == "categorical"
    assert isinstance(r.primary_acceptable, tuple)
    assert isinstance(r.lr_acceptable, tuple)
    assert r.trap_realized_primary in (True, False)  # conflict cell ⇒ verdict is defined
    assert r.planted_correct_primary in (True, False)


def test_agree_cell_has_no_trap_verdict() -> None:
    suite = build_family("pd_control", 0, n_rows=200)
    r = check_cell(suite, family="pd_control", replicate=0, config=_LIGHT)
    # a_prior == known_correct in agree cells ⇒ no trap question to ask.
    assert r.trap_realized_primary is None
    assert r.conflict == "agree"


def test_d4_report_shape(datetime_result) -> None:
    report = d4_report([datetime_result])
    assert set(report) == {
        "d4_satisfied",
        "families_realizing_trap_primary",
        "families_realizing_trap_primary_all_replicates",
        "results",
    }
    assert isinstance(report["d4_satisfied"], bool)
    assert report["results"][0]["family"] == "dc_conflict_datetime"


def test_verify_families_iterates_replicates() -> None:
    results = verify_families(["pd_control"], replicates=1, n_rows=200, config=_LIGHT)
    assert len(results) == 1 and results[0].replicate == 0
