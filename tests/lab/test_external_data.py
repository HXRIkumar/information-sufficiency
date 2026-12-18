import hashlib
from pathlib import Path

import pytest

from aura_proto.lab.external_data import fetch, registry, table_for


def mock_spec(path: Path, src: str):
    test = path / "967.csv"
    test.write_text(src, encoding="utf-8")
    return {
        **registry()[967],
        "sha256": hashlib.sha256(test.read_bytes()).hexdigest(),
        "bytes": test.stat().st_size,
        "expected": len(src.splitlines()) - 1,
        "encoding": ["HasTitle"],
        "numeric": [],
        "imputation": ["Count"],
    }


def test_external_sources_are_distinct_and_measured_in_whole_batches():
    specs = registry()
    assert len(specs) == 12
    assert len({s["sha256"] for s in specs.values()}) == 12
    for i, s in specs.items():
        assert s["url"] == f"https://archive.ics.uci.edu/static/public/{i}/data.csv"
        predictors = s["encoding"] + s["imputation"] + s["numeric"] + s["categorical"]
        assert not set(predictors) & {s["target"], s["entity"]}
        assert 4 <= len(s["encoding"] + s["imputation"]) <= 8
        assert len(predictors) == len(set(predictors))
    assert not set(specs[967]["encoding"]) & {"Domain", "URL", "Title", "label"}


def test_external_test_has_no_raw_domain_and_groups_hosts_before_downsampling(tmp_path):
    s = mock_spec(
        tmp_path,
        "Domain,HasTitle,Count,label,URL\nExample.org,1,NaNN,0,a\n"
        "WWW.example.org.,1,1,1,b\ntest.invalid,0,?,0,c\ndemo.invalid,1,3,1,d\n",
    )
    table, info = table_for(s, tmp_path)
    assert list(table.x) == ["HasTitle", "Count"]
    assert len(table.x) == 3 and info["entity_removed"] == 1
    assert table.x["Count"].isna().sum() == 2
    assert table.y.tolist() == [0, 0, 1]
    assert "example.org" not in str(info).lower()
    (tmp_path / "967.csv").write_text("altered")
    with pytest.raises(ValueError, match="checksum"):
        table_for(s, tmp_path)
    with pytest.raises(ValueError, match="checksum"):
        fetch(s, tmp_path)


def test_external_drop_missing_entity_disallowed(tmp_path):
    s = mock_spec(tmp_path, "Domain,HasTitle,Count,label\n,1,1,0\nabc,0,2,1\n")
    with pytest.raises(ValueError, match="entity"):
        table_for(s, tmp_path)
