import pytest

from aura_proto.lab.experiment import signature as original
from aura_proto.lab.families import family_signature, registry, verify_files


def test_replication_is_separately_versioned_and_never_uses_network(tmp_path):
    assert set(registry()) == {"large", "small", "granite"}
    assert family_signature("large") == original("large")
    assert family_signature("small") == original("small")
    assert family_signature("granite") != original("large")
    with pytest.raises(ValueError, match="Missing"):
        verify_files(tmp_path, "granite")
    with pytest.raises(ValueError):
        family_signature("unexpected")


def test_replication_refuses_modified_weights(tmp_path):
    (tmp_path / "test").write_bytes(b"bad")
    with pytest.raises(ValueError, match="checksum"):
        verify_files(tmp_path, "granite", {"test": {"size": 3, "sha256": "1" * 64}})
