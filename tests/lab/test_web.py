from dataclasses import asdict

from fastapi.testclient import TestClient

from aura_proto.lab.web import create_app
from tests.lab.test_runtime import ROUTER, csvfile


def test_local_workbench_is_private_and_can_run():
    report = {"studies": {"portable": {"extended": {"weights": {}, "policy": asdict(ROUTER)}}}}
    app = create_app(report, 8765, False)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    home = client.get("/")
    assert home.status_code == 200 and "Information Sufficiency" in home.text
    assert home.headers["cache-control"] == "no-store"
    req = {
        "raw": csvfile(),
        "target": "target",
        "budget": 0.25,
        "engine": "portable",
        "model": "lr",
    }
    assert client.post("/api/test", json=req).status_code == 403
    headers = {"X-Aura-Token": app.state.token, "origin": "http://127.0.0.1:8765"}
    ok = client.post("/api/test", headers=headers, json=req)
    assert ok.status_code == 200 and ok.json()["inspections"] == 1
    assert "untrusted-payload" not in ok.text
    assert "matrices_b64" not in ok.json()
    zipped = client.post("/api/test", headers=headers, json={**req, "matrices": "pipeline"})
    assert zipped.status_code == 200 and zipped.json()["matrices_b64"].startswith("UEs")
    assert (
        client.post("/api/test", headers=headers, json={**req, "matrices": "execute"}).status_code
        == 400
    )
    assert (
        client.post(
            "/api/test", headers={**headers, "origin": "https://other.example"}, json=req
        ).status_code
        == 403
    )
    assert (
        client.post("/api/test", headers=headers, json={**req, "engine": "small"}).status_code
        == 400
    )
    assert client.get("/", headers={"host": "other.example"}).status_code == 403
    assert client.get("/api/example").json()["target"] == "class"
    assert client.get("/../.env").status_code == 404
    invalid = client.post("/api/test", json={**req, "raw": "private value"}, headers=headers)
    assert invalid.status_code == 400 and "private value" not in invalid.text


def test_examples_are_local_and_typed():
    report = {"studies": {"portable": {"extended": {"weights": {}, "policy": asdict(ROUTER)}}}}
    app = create_app(report, 8765, False)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    from aura_proto.lab.runtime import prepare_csv

    for key, n, target in [("penguins", 344, "species"), ("phishing", 3000, "Result")]:
        response = client.get("/api/example/" + key)
        assert response.status_code == 200
        example = response.json()
        assert example["target"] == target
        table, _, tasks, skipped = prepare_csv(example["raw"], target, example["tasks"])
        assert len(table.x) == n and not skipped
        if key == "phishing":
            assert len(tasks) == 30 and all(v == "encoding" for _, v in tasks)
    assert client.get("/api/example/unknown").status_code == 404


def test_optional_training_search_is_a_separate_logged_comparison():
    import base64
    import io
    import json
    import zipfile

    report = {"studies": {"portable": {"extended": {"weights": {}, "policy": asdict(ROUTER)}}}}
    app = create_app(report, 8765, False)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    headers = {"X-Aura-Token": app.state.token, "origin": "http://127.0.0.1:8765"}
    req = {"raw": csvfile(), "target": "target", "budget": 0.25}
    base = client.post("/api/test", headers=headers, json=req).json()
    assert "supervised" not in base
    for settings in ({"supervised": True}, {"matrices": "supervised"}):
        result = client.post("/api/test", headers=headers, json={**req, **settings})
        assert result.status_code == 200
        b = result.json()
        assert "untrusted-payload" not in result.text
        assert b["supervised"]["n"] == base["n_test"]
        assert b["inner_audit"]["inner_fits"] == 3 * (1 + 2 * len(base["decisions"]))
        assert b["default"] == base["default"]
        assert b["pipeline"] == base["pipeline"]
        assert b["inspections"] == base["inspections"]
        assert [{k: v for k, v in d.items() if k != "inner"} for d in b["decisions"]] == base[
            "decisions"
        ]
        if settings.get("matrices"):
            with zipfile.ZipFile(io.BytesIO(base64.b64decode(b["matrices_b64"]))) as archive:
                cols = json.loads(archive.read("manifest.json"))["blocks"]
                assert [d["action"] for d in cols] == [d["inner"]["action"] for d in b["decisions"]]
