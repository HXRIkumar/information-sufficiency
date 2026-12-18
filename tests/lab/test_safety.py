import json
import re

from fastapi.testclient import TestClient

from aura_proto.lab.agent import render
from aura_proto.lab.evidence import Request
from aura_proto.lab.web import create_app


def test_browser_rejects_unapproved_scripts_and_has_no_public_endpoints():
    app = create_app({"studies": {}}, 8765)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    response = client.get("/")
    policy = response.headers["Content-Security-Policy"]
    assert "script-src 'unsafe-inline'" not in policy
    assert "script-src 'nonce-" in policy
    nonce = re.search("script-src 'nonce-([^']+)'", policy).group(1)
    assert f'nonce="{nonce}"' in response.text
    assert "frame-ancestors 'none'" in policy
    assert client.get("/openapi.json").status_code == 404
    assert (
        client.get("/api/example/penguins", headers={"host": "not-local.test"}).status_code == 403
    )
    head = {
        "X-Aura-Token": app.state.token,
        "origin": "http://127.0.0.1:8765",
        "content-type": "application/json",
    }
    payload = json.dumps({"raw": "sensitive-local-" + "x" * 5_000_000}).encode()
    too_big = client.post("/api/test", headers=head, content=payload)
    assert too_big.status_code == 413 and "sensitive-local" not in too_big.text


def test_unrecognized_free_text_on_the_end_leaves_prompt_identical():
    for h in ["age", "level", "zip", "income", "untitled", "has_value"]:
        for task in ["transform", "imputation", "encoding"]:
            first = Request.from_header(h, task, "hgb")
            renamed = Request.from_header(h + " ... annotation Θ.", task, "hgb")
            assert [render(first, None, i) for i in range(3)] == [
                render(renamed, None, i) for i in range(3)
            ]
