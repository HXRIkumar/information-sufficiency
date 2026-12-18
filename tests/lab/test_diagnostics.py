import pytest

from aura_proto.lab.analysis import evaluate
from aura_proto.lab.diagnostics import audit, risk_curve, stress, tie_probabilities
from aura_proto.lab.portable import Portable
from tests.lab.test_analysis import cases


def test_tie_expectation_and_strict_selection():
    assert tie_probabilities([2, 1, 1, 0], 2) == [1, 0.5, 0.5, 0]
    assert tie_probabilities([1, 1, 1, 1], 1) == [0.25] * 4
    assert tie_probabilities([1, 1], 0) == [0, 0]
    assert tie_probabilities([1, 1], 2) == [1, 1]
    with pytest.raises(ValueError):
        tie_probabilities([1, 2], 3)


def test_risk_curve_keeps_equal_probabilities_together():
    out = risk_curve([0.7, 0.8, 0.7, 0.8], [True, True, True, False])
    assert [d["coverage"] for d in out["points"]] == [0.5, 1]
    assert out["aurc"] == pytest.approx(0.375)
    assert out["points"][1]["risk"] == pytest.approx(0.25)


def test_tie_diagnostic_and_header_shift_do_not_change_original_data():
    state = evaluate(cases())
    rows = state["rows"]
    for r in rows:
        r["estimated_gain_pp"] = 0
    check = audit(rows)
    assert check["split_ties"] == 4
    assert check["slots_in_ties"] == 4
    assert check["tie_averaged_minus_random_pp"] == pytest.approx(0)
    result = stress(state, Portable({}), "unknown")
    assert result["hints_changed"] == len(rows)
    assert result["inspections"] == 4
    assert all(r["request"]["tag"] != "unknown" for r in rows)
    with pytest.raises(ValueError):
        stress(state, Portable({}), "free text")
