import csv
import math

import pytest
from sklearn.metrics import cohen_kappa_score

from aura_proto.lab.raters import agreement, compare, packet, write_packets


def test_packets_are_randomized_and_deliberately_exclude_results():
    left, right = packet("A"), packet("B")
    assert len(left) == len(right) == 24
    assert len({v["source"] for v in left}) == 12
    assert {r["item"] for r in left} == {r["item"] for r in right}
    assert [r["item"] for r in left] != [r["item"] for r in right]
    for r in left:
        assert r["suitability"] == r["leakage"] == ""
        assert not set(r) & {"score", "improvement", "correct_action", "agent", "class_prevalence"}


def test_cohen_reference_and_undefined_constant_case():
    a = ["yes", "yes", "unknown", "no"]
    b = ["yes", "unknown", "unknown", "yes"]
    v = agreement(a, b)
    assert v["observed"] == 0.5
    assert math.isclose(v["kappa"], cohen_kappa_score(a, b))
    assert agreement(["yes"] * 6, ["yes"] * 6)["kappa"] is None
    with pytest.raises(ValueError):
        agreement(["yes"], ["yes", "no"])


def test_unreviewed_packets_refuse_to_generate_any_statistics(tmp_path):
    write_packets(tmp_path)
    a, b = [tmp_path / f"reviewer-{k}.csv" for k in "AB"]
    with pytest.raises(ValueError, match="Incomplete"):
        compare(a, b)
    with pytest.raises(FileExistsError):
        write_packets(tmp_path)
    for idx, path in enumerate([a, b]):
        with path.open() as f:
            labels = list(csv.DictReader(f))
        for j, r in enumerate(labels):
            r.update(suitability="yes", leakage="possible" if j == idx == 0 else "low")
        with path.open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(labels[0]))
            writer.writeheader()
            writer.writerows(labels)
    result = compare(a, b)
    assert result["leakage"]["observed"] == pytest.approx(23 / 24)
    assert len(result["resolve"]) == 1
    with pytest.raises(ValueError):
        compare(b, b)
    a.write_text(a.read_text().replace("encoding", "reviewed", 1))
    with pytest.raises(ValueError):
        compare(a, b)
