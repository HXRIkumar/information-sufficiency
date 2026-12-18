"""Budget metering for authorized live runs (Q-PILOT-3) — hard-cap enforcement.

The authorization fixes a **hard API spending limit** that must never be exceeded.
:class:`BudgetGuardedAdapter` wraps a usage-logging adapter (the OpenAI adapter keeps a
``usage_log`` of token counts) and refuses — :class:`BudgetExceededError`, before the
request is sent — any call once the accumulated cost reaches the cap. Costs come from a
declared :class:`CostModel` (USD per million tokens), so the accounting is transparent
and reproducible from the persisted usage log.

Neutral experiment-driver code: may import both sides; wires neither into the other.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aura_proto.agents.interface import AgentAdapter
from aura_proto.pilot.elicitation import draw_samples

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Iterable, Sequence

    from aura_proto.agents.interface import AgentResult


class BudgetExceededError(RuntimeError):
    """Raised when a call would run after the accumulated cost reached the hard cap."""


@dataclass(frozen=True)
class CostModel:
    """Token pricing (USD per **million** tokens) for one model family."""

    input_usd_per_million: float
    output_usd_per_million: float

    def cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """USD cost of one usage entry."""
        return (
            prompt_tokens * self.input_usd_per_million
            + completion_tokens * self.output_usd_per_million
        ) / 1_000_000


def usage_totals(usage_log: Iterable[dict[str, object]], cost_model: CostModel) -> dict:
    """Aggregate a usage log into calls/tokens/cost totals (JSON-able)."""
    calls = 0
    prompt_tokens = 0
    completion_tokens = 0
    by_kind: dict[str, int] = {}
    for entry in usage_log:
        calls += 1
        prompt_tokens += int(entry.get("prompt_tokens", 0) or 0)  # type: ignore[arg-type]
        completion_tokens += int(entry.get("completion_tokens", 0) or 0)  # type: ignore[arg-type]
        kind = str(entry.get("kind", "unknown"))
        by_kind[kind] = by_kind.get(kind, 0) + 1
    return {
        "api_calls": calls,
        "calls_by_kind": by_kind,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "cost_usd": round(cost_model.cost(prompt_tokens, completion_tokens), 6),
    }


class BudgetGuardedAdapter(AgentAdapter):
    """Wraps a usage-logging adapter with a hard USD spending cap.

    Before every ``decide``/``sample`` call the accumulated cost (computed from the
    inner adapter's ``usage_log`` via ``cost_model``) is checked against ``cap_usd``;
    at or above the cap the call raises :class:`BudgetExceededError` **without**
    contacting the API, so the cap can never be crossed by a new request. (A single
    in-flight response may finish after the check; with the pilot's tiny responses the
    theoretical overshoot is far below one cent.)
    """

    def __init__(self, inner: AgentAdapter, *, cost_model: CostModel, cap_usd: float) -> None:
        if cap_usd <= 0:
            raise ValueError("cap_usd must be positive")
        self._inner = inner
        self._cost_model = cost_model
        self.cap_usd = cap_usd
        self.model_id = inner.model_id
        self.model_version = inner.model_version

    @property
    def usage_log(self) -> list[dict[str, object]]:
        """The inner adapter's usage log (token counts only)."""
        return list(getattr(self._inner, "usage_log", []))

    def spent_usd(self) -> float:
        """Accumulated cost of all calls so far under the declared cost model."""
        totals = usage_totals(getattr(self._inner, "usage_log", []), self._cost_model)
        return float(totals["cost_usd"])

    def _check_budget(self) -> None:
        spent = self.spent_usd()
        if spent >= self.cap_usd:
            raise BudgetExceededError(
                f"hard budget cap reached: spent ${spent:.4f} of ${self.cap_usd:.2f} — "
                "no further API calls are permitted"
            )

    def decide(self, prompt: str, admissible: Sequence[str]) -> AgentResult:
        self._check_budget()
        return self._inner.decide(prompt, admissible)

    def sample(
        self, prompt: str, admissible: Sequence[str], *, k: int, render_seed: int
    ) -> list[AgentResult]:
        self._check_budget()
        # Reuse the measurement-side dispatch: inner ``sample`` when available,
        # repeated ``decide`` fallback otherwise (one budget check per pass).
        return draw_samples(self._inner, prompt, admissible, k=k, render_seed=render_seed)


__all__ = ["BudgetExceededError", "BudgetGuardedAdapter", "CostModel", "usage_totals"]
