"""Agent measurement side (M-AGENT, Roadmap Phase D / Phase 5A smoke harness).

Public API:

- Contract & parsing (offline, no SDK): :class:`AgentAdapter`, :class:`AgentResult`,
  :func:`parse_response`, :class:`RecordedAdapter`.
- Fixed prompt: :func:`build_prompt`.
- OpenAI adapter (lazy ``openai`` import; env-only key): :class:`OpenAIAdapter`,
  :func:`load_dotenv_if_available`, :func:`resolve_model`, :data:`DEFAULT_MODEL`.
- Smoke runner: :func:`run_smoke`, :data:`MAX_SMOKE_CALLS`.

This package is strictly measurement-side: it must never import ``oracle`` or
``labeling`` (enforced by the independence guard).
"""

from __future__ import annotations

from .interface import AgentAdapter, AgentResult, RecordedAdapter, parse_response
from .openai_adapter import (
    DEFAULT_MODEL,
    OpenAIAdapter,
    load_dotenv_if_available,
    resolve_model,
)
from .prompt import build_prompt
from .smoke import MAX_SMOKE_CALLS, run_smoke

__all__ = [
    "DEFAULT_MODEL",
    "MAX_SMOKE_CALLS",
    "AgentAdapter",
    "AgentResult",
    "OpenAIAdapter",
    "RecordedAdapter",
    "build_prompt",
    "load_dotenv_if_available",
    "parse_response",
    "resolve_model",
    "run_smoke",
]
