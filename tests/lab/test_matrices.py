import io
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from aura_proto.lab.matrices import build_matrices
from aura_proto.lab.portable import Portable
from aura_proto.lab.runtime import apply_csv, prepare_csv
from tests.lab.test_runtime import ROUTER, csvfile


def test_download_uses_training_statistics_and_preserves_the_split():
    raw = csvfile()
    run = apply_csv(raw, "target", "lr", 0.25, Portable({}), ROUTER, screen_table={})
    table, fold, steps, _ = prepare_csv(raw, "target", {})
    content = build_matrices(raw, "target", {}, run["decisions"], "selective")
    with ZipFile(io.BytesIO(content)) as zipfile:
        assert set(zipfile.namelist()) == {"train.csv", "test.csv", "manifest.json", "README.txt"}
        train = pd.read_csv(zipfile.open("train.csv"))
        test = pd.read_csv(zipfile.open("test.csv"))
        meta = json.loads(zipfile.read("manifest.json"))
        assert all(b"untrusted-payload" not in zipfile.read(f) for f in zipfile.namelist())
    assert np.array_equal(table.y[list(fold.test)], test.pop("target_id"))
    assert np.array_equal(table.y[list(fold.train)], train.pop("target_id"))
    assert len(train) + len(test) == 120
    assert list(train) == list(test)
    assert abs(train.iloc[:, 0].mean()) < 1e-10
    assert train.shape[1] == meta["features"]
    assert len(meta["blocks"]) == len(steps)


def test_download_rejects_arbitrary_recipes_or_reordered_rows():
    raw = csvfile()
    run = apply_csv(raw, "target", "lr", 0.25, Portable({}), ROUTER)
    with pytest.raises(ValueError):
        build_matrices(raw, "target", {}, run["decisions"][1:], "pipeline")
    with pytest.raises(ValueError):
        build_matrices(raw, "target", {}, run["decisions"], "injected")
    run["decisions"][0]["after"] = "ordinal"
    with pytest.raises(ValueError):
        build_matrices(raw, "target", {}, run["decisions"], "pipeline")
