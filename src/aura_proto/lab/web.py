"""Local-only research workbench. No analytics, external content, or stored uploads."""

from __future__ import annotations

import base64
import importlib.util
import json
import os
import secrets
import tempfile
import threading
import webbrowser
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sklearn.exceptions import ConvergenceWarning
from starlette.concurrency import run_in_threadpool

from aura_proto.lab.appdata import supplement
from aura_proto.lab.families import open_voter, registry
from aura_proto.lab.matrices import build_matrices
from aura_proto.lab.policy import GainPolicy
from aura_proto.lab.portable import Portable
from aura_proto.lab.review_csv import add_supervised, input_review
from aura_proto.lab.runtime import LLM, MAX_BYTES, apply_csv
from aura_proto.lab.samples import sample

SITE = Path(__file__).with_name("site")


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    raw: str = Field(max_length=MAX_BYTES)
    target: str = Field(max_length=100)
    budget: float = Field(ge=0, le=1)
    model: Literal["lr", "hgb"] = "lr"
    engine: Literal["portable", "small", "large", "granite"] = "portable"
    positive_only: bool = False
    supervised: bool = False
    matrices: Literal["pipeline", "selective", "default", "schema", "supervised"] | None = None
    tasks: dict[str, str] = Field(default_factory=dict, max_length=40)


def html(report: dict, token: str = "", engines: tuple[str, ...] = ()) -> str:
    def load(name):
        return (SITE / name).read_text(encoding="utf-8")

    payload = json.dumps(
        {"report": report, "token": token, "engines": engines},
        allow_nan=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    return (
        load("index.html")
        .replace("__AURA_CSS__", load("style.css"))
        .replace("__AURA_JS__", load("app.js"))
        .replace("__AURA_DATA__", payload)
    )


def _check(run: Run, report: dict):
    review = input_review(run.raw, run.target, run.tasks)
    weights = report["studies"][run.engine]["extended"]
    with tempfile.TemporaryDirectory() as tmp:
        voter = None
        if run.engine == "portable":
            model = Portable(weights["weights"])
        else:
            voter = open_voter(run.engine, Path(".local-models"), Path(tmp) / "votes.db")
            model = LLM(voter)
        try:
            output = apply_csv(
                run.raw,
                run.target,
                run.model,
                run.budget,
                model,
                GainPolicy(**weights["policy"]),
                run.tasks,
                weights.get("screen"),
                run.positive_only,
            )
            output["review"] = review
            if run.supervised or run.matrices == "supervised":
                add_supervised(output, run.raw, run.target, run.tasks)
            if run.matrices:
                archive = build_matrices(
                    run.raw, run.target, run.tasks, output["decisions"], run.matrices
                )
                output["matrices_b64"] = base64.b64encode(archive).decode("ascii")
            return output
        finally:
            if voter:
                voter.close()


def create_app(report: dict, port: int, allow_mlx: bool = False) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    token = secrets.token_urlsafe(32)
    app.state.token = token

    def available(name):
        if name == "portable":
            return True
        if not allow_mlx or importlib.util.find_spec("mlx_lm") is None:
            return False
        spec = registry()[name]
        path = Path(".local-models") / spec["id"].split("/")[-1]
        return all(
            (path / f).is_file() and (path / f).stat().st_size == entry["size"]
            for f, entry in spec["files"].items()
        )

    engines = tuple(
        k
        for k in ("portable", "small", "large", "granite")
        if k in report["studies"] and available(k)
    )
    home = html(report, token, engines)
    busy = threading.Lock()

    @app.middleware("http")
    async def protect(request: Request, call_next):
        host = request.headers.get("host", "")
        if host not in hosts:
            return JSONResponse({"error": "Loopback only"}, 403)
        if request.method == "POST" and (
            request.headers.get("origin") != "http://" + host
            or request.headers.get("x-aura-token") != token
            or request.headers.get("content-type", "").split(";")[0] != "application/json"
        ):
            return JSONResponse({"error": "Refresh the local page and retry."}, 403)
        request.state.nonce = secrets.token_urlsafe(24)
        response = await call_next(request)
        response.headers.update(
            {
                "cache-control": "no-store",
                "referrer-policy": "no-referrer",
                "x-content-type-options": "nosniff",
                "x-frame-options": "DENY",
                "content-security-policy": (
                    f"default-src 'none'; script-src 'nonce-{request.state.nonce}'; "
                    "style-src 'unsafe-inline'; img-src data:; connect-src 'self'; "
                    "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
                ),
            }
        )
        return response

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        return home.replace("<script>", f'<script nonce="{request.state.nonce}">', 1)

    @app.get("/api/example")
    def example():
        return sample("wine")

    @app.get("/api/example/{key}")
    def selected_example(key: str):
        try:
            return sample(key)
        except (ValueError, OSError):
            return JSONResponse({"error": "Example unavailable"}, 404)

    @app.post("/api/test")
    async def test(request: Request):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 5_000_000:
                return JSONResponse({"error": "Use a CSV smaller than 4 MB."}, 413)
            body.extend(chunk)
        try:
            item = Run.model_validate_json(body)
        except ValidationError:
            return JSONResponse({"error": "Invalid file or experiment settings."}, 400)
        if item.engine not in engines:
            return JSONResponse({"error": "Engine unavailable. Select the portable model."}, 400)
        if not busy.acquire(blocking=False):
            return JSONResponse({"error": "A local evaluation is running. Retry shortly."}, 409)
        try:
            result = await run_in_threadpool(_check, item, report)
            return JSONResponse(result)
        except (OSError, ImportError, RuntimeError):
            return JSONResponse({"error": "Local model unavailable. Use the portable model."}, 400)
        except ConvergenceWarning:
            return JSONResponse({"error": "Model did not converge. Review feature scales."}, 400)
        except ValueError as exc:
            # Forward only controlled, constant validation errors. Never echo cell contents.
            msg = str(exc)
            safe = msg.startswith(
                (
                    "Use ",
                    "Choose ",
                    "At least ",
                    "Check CSV",
                    "Keep ",
                    "Invalid ",
                    "No usable",
                    "A numeric",
                    "An input is an exact training copy",
                    "Numeric inputs",
                    "Every fold",
                    "The supervised search needs",
                    "Equivalent rows",
                    "Possible target copy in CSV column",
                )
            )
            return JSONResponse(
                {"error": msg if safe else "Check data types and class counts."}, 400
            )
        finally:
            busy.release()

    return app


def serve(folder: Path, port: int, open_tab: bool, allow_mlx: bool):
    import uvicorn

    if not 1024 <= port <= 65535:
        raise ValueError("Use a local port in 1024–65535")
    os.environ["HF_HUB_OFFLINE"] = "1"
    app = create_app(supplement(folder), port, allow_mlx)

    class WorkbenchServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if open_tab and self.started:
                webbrowser.open(f"http://127.0.0.1:{port}/")

    config = uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False)
    WorkbenchServer(config).run()
