from dataclasses import replace

import pytest

from aura_proto.lab.experiment import inspect_cases, measure, read, save
from tests.lab.test_decisions import FirstOnly
from tests.lab.test_scoring import fixture


def test_heldout_rows_and_all_targets_cannot_change_prompt_and_operating_inputs(tmp_path):
    t, f = fixture()
    requests = [("region", "encoding"), ("age", "imputation")]
    old = inspect_cases(t, f, requests, FirstOnly())
    new = replace(t, x=t.x.copy(), y=1 - t.y)
    new.x.iloc[list(f.test), 0] = "secret category"
    new.x.iloc[list(f.test), 2] = 1e8
    assert old == inspect_cases(new, f, requests, FirstOnly())
    outcomes, fits = measure(t, f, requests)
    assert len(outcomes) == len(old) == 4
    assert 0 < fits <= 12
    assert set(old) == set(outcomes)
    assert "balanced_accuracy" not in str(old)
    assert "probabilities" not in str(outcomes)
    p = tmp_path / "run.json"
    save(p, {"cases": old})
    assert len(read(p)["cases"]) == 4
    p.write_bytes(p.read_bytes().replace(b"one_hot", b"invalid"))
    with pytest.raises(ValueError, match="checksum"):
        read(p)
