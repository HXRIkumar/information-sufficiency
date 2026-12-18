"""Agent adapter interface (M-AGENT, Roadmap D1) — Phase 5A smoke harness.

Defines the measurement-side contract: given a fixed prompt (task framing +
rendered representation ``R_ℓ(d)``) and the admissible decision set ``A_t``, an
adapter returns a structured :class:`AgentResult` — a decision label, a confidence
in ``[0, 1]``, and the model's **raw output verbatim**. Parsing is robust: on
failure the raw output is kept and the result is marked ``parsed=False`` (the
caller records it; nothing is silently dropped and nothing crashes).

This module is measurement-side and pure (no network, no SDK import). It must not
import ``oracle``/``labeling`` (independence guard). The concrete OpenAI adapter
lives in :mod:`aura_proto.agents.openai_adapter`; an offline :class:`RecordedAdapter`
here replays a canned response for deterministic tests.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence


@dataclass(frozen=True)
class AgentResult:
    """One agent elicitation outcome.

    ``decision_label`` is a member of the instance's ``A_t`` or ``None`` when the
    response could not be parsed to an admissible label. ``raw_output`` is the
    model's text verbatim (snapshotted for reproducibility, MR5).
    """

    decision_label: str | None
    confidence: float | None
    raw_output: str
    parsed: bool


def _try_json(raw: str) -> dict[str, Any] | None:
    """Parse ``raw`` as a JSON object, tolerating surrounding prose/code fences."""
    for candidate in (raw, *_brace_blocks(raw)):
        try:
            obj = json.loads(candidate)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _brace_blocks(raw: str) -> list[str]:
    """Candidate ``{...}`` substrings (greedy + first-balanced), for fenced/wrapped output."""
    blocks: list[str] = []
    start = raw.find("{")
    end = raw.rfind("}")
    if 0 <= start < end:
        blocks.append(raw[start : end + 1])
    return blocks


def _coerce_confidence(value: Any) -> float | None:
    """Coerce a confidence to a float clamped to ``[0, 1]`` (``None`` if not numeric)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
    elif isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if not match:
            return None
        num = float(match.group())
    else:
        return None
    return max(0.0, min(1.0, num))


def _scan_label(raw: str, admissible: Sequence[str]) -> str | None:
    """Find an admissible label mentioned as a whole token in ``raw`` (case-insensitive)."""
    lowered = raw.lower()
    found: list[tuple[int, str]] = []
    for label in admissible:
        match = re.search(rf"\b{re.escape(label.lower())}\b", lowered)
        if match is not None:
            found.append((match.start(), label))
    if not found:
        return None
    # Earliest mention wins; ties broken by the registry order (stable).
    found.sort(key=lambda pair: pair[0])
    return found[0][1]


def _scan_confidence(raw: str) -> float | None:
    """Best-effort confidence from free text (a number near the word 'confidence')."""
    match = re.search(r"confidence[\"'\s:]*([01](?:\.\d+)?|0?\.\d+)", raw, re.IGNORECASE)
    return _coerce_confidence(match.group(1)) if match else None


def parse_response(raw: str, admissible: Sequence[str]) -> AgentResult:
    """Parse a model response into an :class:`AgentResult` (never raises).

    Tries JSON first (``{"decision": ..., "confidence": ...}``), then falls back to
    scanning the text for an admissible label and a confidence number. Only labels
    in ``admissible`` are accepted; an out-of-set or absent label yields
    ``decision_label=None`` and ``parsed=False``.
    """
    admissible = tuple(admissible)
    decision: str | None = None
    confidence: float | None = None

    obj = _try_json(raw)
    if obj is not None:
        candidate = obj.get("decision")
        if isinstance(candidate, str) and candidate.strip() in admissible:
            decision = candidate.strip()
        confidence = _coerce_confidence(obj.get("confidence"))

    if decision is None:
        decision = _scan_label(raw, admissible)
    if confidence is None:
        confidence = _scan_confidence(raw)

    return AgentResult(
        decision_label=decision,
        confidence=confidence,
        raw_output=raw,
        parsed=decision is not None,
    )


class AgentAdapter(ABC):
    """Queries one model family for a single-instance decision.

    Implementations carry ``model_id`` (the queried model) and ``model_version``
    (the exact pinned version, recorded in provenance). :meth:`decide` receives the
    exact prompt (recorded verbatim by the caller) and the admissible set.
    """

    model_id: str
    model_version: str

    @abstractmethod
    def decide(self, prompt: str, admissible: Sequence[str]) -> AgentResult:
        """Return the agent's decision for ``prompt`` (parsed against ``admissible``)."""


class RecordedAdapter(AgentAdapter):
    """An offline adapter that replays a fixed raw output through :func:`parse_response`.

    Deterministic and network-free — used for the offline smoke/plumbing tests so
    ``pytest`` is green without an API key.
    """

    def __init__(
        self,
        raw_output: str,
        *,
        model_id: str = "recorded",
        model_version: str = "recorded-0",
    ) -> None:
        self._raw_output = raw_output
        self.model_id = model_id
        self.model_version = model_version

    def decide(self, prompt: str, admissible: Sequence[str]) -> AgentResult:
        return parse_response(self._raw_output, admissible)


__all__ = ["AgentAdapter", "AgentResult", "RecordedAdapter", "parse_response"]
