import pytest

from aura_proto.lab.oracle_stability import acceptable, align, summarize


def row(fold, *, scores=(0.7, 0.7, 0.6), source=1, group="a", column="X", action="ordinal"):
    return {
        "source": source,
        "group": group,
        "model": "lr",
        "task": "encoding",
        "column": column,
        "fold": fold,
        "default": "one_hot",
        "choice": action,
        "ba": dict(zip(("one_hot", "ordinal", "frequency"), scores, strict=True)),
    }


def test_tolerance_in_pp_and_numerical_boundary():
    r = row(0, scores=(0.745, 0.75, 0.74499))
    assert acceptable(r, 0.5) == {"one_hot", "ordinal"}
    assert acceptable(r, 0) == {"ordinal"}
    assert acceptable(row(0), 0) == {"one_hot", "ordinal"}


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 1.1])
def test_requires_finite_probabilities(bad):
    with pytest.raises(ValueError):
        acceptable(row(0, scores=(bad, 0.6, 0.5)), 0.5)


def test_folds_cannot_be_substituted_or_repeated():
    with pytest.raises(ValueError):
        align([row(0), row(1)])
    with pytest.raises(ValueError):
        align([row(0), row(1), row(1)])
    with pytest.raises(ValueError):
        align([row(0), row(1), row(2, group="other")])


def test_common_action_can_survive_without_a_single_stable_winner():
    records = [row(0), row(1, scores=(0.5, 0.75, 0.6)), row(2, scores=(0.5, 0.7, 0.7))]
    s = summarize(records, 0.5)
    assert s["fields"] == 1 and s["shared"] == 1 and s["stable_unique"] == 0
    assert [s["unique"], s["two"], s["three"]] == [1, 2, 0]
    assert s["only_inner"] == 2 and s["only_default"] == 0
    assert s["always_default"] == s["always_alternative_only"] == 0


def test_all_folds_clear_and_repeatedly_call_for_the_same_change():
    records = [row(i, scores=(0.6, 0.75, 0.6)) for i in range(3)]
    s = summarize(records, 0.5)
    assert s["shared"] == s["stable_unique"] == s["always_alternative_only"] == 1
    assert s["default_ok"] == s["only_default"] == 0
    assert s["inner_ok"] == s["only_inner"] == 3


def test_pairwise_compatible_but_no_common_action_in_all_three_folds():
    s = summarize([row(0), row(1, scores=(0.6, 0.7, 0.7)), row(2, scores=(0.7, 0.6, 0.7))], 0)
    assert s["shared"] == s["stable_unique"] == 0
    assert s["two"] == 3 and s["only_inner"] == s["only_default"] == 1


def test_groups_equal_weight_despite_different_numbers_of_fields_and_sources():
    data = []
    for i in range(3):
        data.extend(
            [
                row(i),
                row(i, column="Y"),
                row(i, source=2, scores=(0.6, 0.75, 0.6)),
                row(i, group="b", source=3, scores=(0.6, 0.75, 0.6)),
            ]
        )
    s = summarize(data, 0.5)
    assert s["default_ok"] == 6 and s["cases"] == 12
    assert s["group_rates"]["default_ok"] == 0.25
    assert s["group_rates"]["stable_unique"] == 0.75
