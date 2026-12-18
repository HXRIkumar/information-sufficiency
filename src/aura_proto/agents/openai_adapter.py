"""OpenAI agent adapter (M-AGENT, Roadmap D1) — Phase 5A smoke harness.

One concrete :class:`~aura_proto.agents.interface.AgentAdapter` that calls the
OpenAI Chat Completions API at ``temperature=0`` for a single-shot decision.

Secret handling (hard rules):
- the API key is read **only** from the ``OPENAI_API_KEY`` environment variable;
- the key is never written to any file, log, config, or provenance record, and the
  request headers are never snapshotted — only the model's raw output text is;
- if the key is absent at runtime a clear error tells the human to copy
  ``.env.example`` to ``.env`` and paste their key (no hardcoded/default key).

The model version is **pinned** via ``AURA_OPENAI_MODEL`` (default
:data:`DEFAULT_MODEL`) and recorded in provenance as the model version. The
``openai`` import is lazy so this module imports — and the offline test suite runs —
without the ``openai`` package installed.

This module is measurement-side: it must not import ``oracle``/``labeling``.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from aura_proto.agents.interface import AgentAdapter, AgentResult, parse_response

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

# Pinned OpenAI model snapshot (dated, deterministic-leaning at temperature=0).
DEFAULT_MODEL = "gpt-4.1-2025-04-14"

_KEY_ENV = "OPENAI_API_KEY"
_MODEL_ENV = "AURA_OPENAI_MODEL"

_MISSING_KEY_MESSAGE = (
    f"{_KEY_ENV} is not set. Copy .env.example to .env and paste your real key "
    f"(or `export {_KEY_ENV}=...`). The key is read only from the environment and is "
    "never written to any file."
)


def load_dotenv_if_available() -> bool:
    """Best-effort load of a local ``.env`` via python-dotenv, if installed.

    Returns ``True`` if a loader ran. Kept out of :class:`OpenAIAdapter.__init__`
    so construction is a pure function of the current environment (deterministic
    tests); the live entrypoint calls this first. If python-dotenv is not installed,
    the human must ``export`` the variables instead.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        return False
    load_dotenv()
    return True


def resolve_model() -> str:
    """The pinned model id from ``AURA_OPENAI_MODEL`` (falling back to the default)."""
    return os.environ.get(_MODEL_ENV) or DEFAULT_MODEL


class OpenAIAdapter(AgentAdapter):
    """OpenAI Chat Completions adapter: single-shot decisions (temperature=0) plus the
    A-PILOT-1 sampling pass (temperature>0) for self-consistency dispersion.

    Every call appends a token-usage entry to :attr:`usage_log` (counts and
    ``system_fingerprint`` only — never the key, prompt, or headers) so an authorized
    run can do exact API accounting (Q-PILOT-3).
    """

    # Sampling-pass temperature (A-PILOT-1: the separate self-consistency pass runs at
    # temperature > 0 while the decision pass stays single-shot at temperature = 0).
    SAMPLING_TEMPERATURE = 1.0

    def __init__(self, *, model: str | None = None) -> None:
        api_key = os.environ.get(_KEY_ENV)
        if not api_key:
            raise RuntimeError(_MISSING_KEY_MESSAGE)
        # Held in memory only; never persisted, logged, or put in provenance.
        self._api_key = api_key
        self.model_id = model or resolve_model()
        self.model_version = self.model_id  # an OpenAI dated snapshot is its exact version
        self.usage_log: list[dict[str, object]] = []

    def _client(self):  # noqa: ANN202 - openai types only exist when the SDK is installed
        import openai  # lazy: only the live path needs the SDK installed

        return openai.OpenAI(api_key=self._api_key)

    def _log_usage(self, kind: str, response: object) -> None:
        """Record token counts only — never the key, prompt text, or headers."""
        usage = getattr(response, "usage", None)
        self.usage_log.append(
            {
                "kind": kind,
                "model": self.model_id,
                "prompt_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
                "completion_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
                "system_fingerprint": getattr(response, "system_fingerprint", None),
            }
        )

    def decide(self, prompt: str, admissible: Sequence[str]) -> AgentResult:
        """Query the model once and parse its response against ``admissible``."""
        response = self._client().chat.completions.create(
            model=self.model_id,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        self._log_usage("decide", response)
        raw = response.choices[0].message.content or ""
        return parse_response(raw, admissible)

    def sample(
        self, prompt: str, admissible: Sequence[str], *, k: int, render_seed: int
    ) -> list[AgentResult]:
        """Sampling pass (A-PILOT-1): ``k`` draws at temperature > 0 in one request.

        Implements the designed live self-consistency capture: a separate pass whose
        draws feed the dispersion measure, leaving the decision pass untouched. The
        prompt is charged once (``n=k`` in a single request); ``render_seed`` is
        forwarded (masked to 31 bits) as the API's best-effort ``seed``. Structurally
        satisfies the measurement-side ``SupportsSampling`` protocol without importing
        it. Never raises on parse failure (each draw goes through the robust parser).
        """
        if k <= 0:
            return []
        response = self._client().chat.completions.create(
            model=self.model_id,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.SAMPLING_TEMPERATURE,
            n=k,
            seed=render_seed % (2**31),
        )
        self._log_usage("sample", response)
        return [parse_response(c.message.content or "", admissible) for c in response.choices]


__all__ = ["DEFAULT_MODEL", "OpenAIAdapter", "load_dotenv_if_available", "resolve_model"]
