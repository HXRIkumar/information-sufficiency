import numpy as np
import pandas as pd
import pytest

from aura_proto.lab.data import catalog, folds, read_table


def test_duplicate_predictors_never_cross_folds_and_each_row_is_scored_once():
    x = pd.DataFrame({"x": np.repeat(np.arange(120), 2), "z": ["b"] * 240})
    y = np.arange(240) % 3
    parts = list(folds(x, y, seed=15))
    assert len(parts) == 3
    seen = []
    for fold in parts:
        assert not set(x.iloc[list(fold.train)].x) & set(x.iloc[list(fold.test)].x)
        assert set(y[list(fold.test)]) == {0, 1, 2}
        seen += list(fold.test)
    assert sorted(seen) == list(range(240))


def test_cached_source_rejects_tampering(tmp_path):
    spec = catalog()[31]
    (tmp_path / "31.arff").write_text("different data")
    with pytest.raises(ValueError, match="checksum"):
        read_table(spec, tmp_path)
