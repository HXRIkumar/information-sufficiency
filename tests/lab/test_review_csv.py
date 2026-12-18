import json

import pytest
from fastapi.testclient import TestClient

from aura_proto.lab.review_csv import input_review
from aura_proto.lab.samples import sample
from aura_proto.lab.web import create_app


def proxy():
    return "amount,hidden,group\n" + "".join(
        f"{i / 13},value-{(i + 1) % 3},class-{i % 3}\n" for i in range(120)
    )


def test_check_targets_training_aliases_including_missing_categories():
    raw = proxy()
    with pytest.raises(ValueError, match="column 2"):
        input_review(raw, "group", {})
    with pytest.raises(ValueError, match="column 2"):
        input_review(raw.replace("value-1", "?"), "group", {})
    data = input_review(raw, "group", {"hidden": "ignore"})
    assert data["classes"] == 3 and data["overlap"] == 0
    assert "value-" not in json.dumps(data) and "class-" not in json.dumps(data)


def test_only_the_app_user_can_see_a_safe_hint_to_exclude_the_encoded_target():
    app = create_app({"studies": {"portable": {"extended": {}}}}, 8765, False)
    url = "http://127.0.0.1:8765"
    client = TestClient(app, base_url=url)
    res = client.post(
        "/api/test",
        json={"raw": proxy(), "target": "group", "budget": 0.25},
        headers={"X-Aura-Token": app.state.token, "Origin": url},
    )
    assert res.status_code == 400 and "column 2" in res.text
    assert "class-" not in res.text and "value-" not in res.text


@pytest.mark.parametrize("name", ("penguins", "phishing", "wine"))
def test_public_examples_receive_a_split_audit(name):
    ex = sample(name)
    stats = input_review(ex["raw"], ex["target"], ex["tasks"])
    assert stats["overlap"] == 0
    assert stats["least_train"] >= 1 and stats["least_test"] >= 1
    assert stats["classes"] in {2, 3}
