import pytest

from aura_proto.lab.cli import main


def test_cli_lists_versioned_catalog_without_network(capsys):
    main(["catalog"])
    msg = capsys.readouterr().out
    assert "German credit" in msg and "Phishing indicators" in msg
    with pytest.raises(SystemExit):
        main(["fetch", "--ids", "987654"])


def test_cli_does_not_silently_fetch_or_run_model_on_upload(tmp_path):
    with pytest.raises(SystemExit):
        main(["apply", str(tmp_path / "unknown.csv"), "--target", "y"])
