"""Offline, deterministic stub adapter for pilot tests (E1/E2 fixtures) — Phase 5B.

:class:`StubAdapter` is a network-free :class:`~aura_proto.agents.interface.AgentAdapter`
that synthesizes raw JSON output and parses it through the *real* parser
(:func:`~aura_proto.agents.interface.parse_response`), so the raw text is snapshotted
verbatim exactly like a live adapter and the parse path is genuinely exercised.

It can be configured to be a "perfect" agent (always a chosen label), an
"over-reliant" agent (always the wrong prior), or — for self-consistency tests — to
return a controlled distribution of sampled decisions, either as an exact
``sample_sequence`` (cycled to ``k``) or a seeded categorical ``sample_distribution``.
All randomness is seeded via :func:`~aura_proto.common.seeds.derive_seed` (no bare
``random``), so dispersion is deterministically checkable.

This module is measurement-side: it imports no ``oracle``/``labeling`` code.
"""

from __future__ import annotations

import json
import random
from typing import TYPE_CHECKING

from aura_proto.agents.interface import AgentAdapter, parse_response
from aura_proto.common.seeds import derive_seed

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Mapping, Sequence

    from aura_proto.agents.interface import AgentResult


class StubAdapter(AgentAdapter):
    """A scriptable, network-free adapter implementing ``decide`` and ``sample``.

    Args:
        decision: the single-shot label to return; ``None`` ⇒ the first admissible
            label. A label outside ``A_t`` is returned verbatim and parses as
            ``unparsed`` (useful for the unparsed-handling path).
        confidence: the verbalized confidence reported on every draw.
        sample_sequence: exact labels for the sampling pass, cycled to length ``k``
            (deterministic — used for exact-value dispersion tests).
        sample_distribution: ``{label: weight}`` categorical sampled with a seed
            derived from ``render_seed`` (used for seeded-dispersion determinism).
    """

    def __init__(
        self,
        *,
        decision: str | None = None,
        confidence: float | None = 1.0,
        sample_sequence: Sequence[str] | None = None,
        sample_distribution: Mapping[str, float] | None = None,
        model_id: str = "stub",
        model_version: str = "stub-0",
    ) -> None:
        self._decision = decision
        self._confidence = confidence
        self._sample_sequence = tuple(sample_sequence) if sample_sequence is not None else None
        self._sample_distribution = (
            tuple(sample_distribution.items()) if sample_distribution else None
        )
        self.model_id = model_id
        self.model_version = model_version

    def _raw(self, label: str) -> str:
        return json.dumps({"decision": label, "confidence": self._confidence})

    def _default_label(self, admissible: Sequence[str]) -> str:
        if self._decision is not None:
            return self._decision
        return admissible[0] if admissible else ""

    def decide(self, prompt: str, admissible: Sequence[str]) -> AgentResult:
        return parse_response(self._raw(self._default_label(admissible)), admissible)

    def sample(
        self, prompt: str, admissible: Sequence[str], *, k: int, render_seed: int
    ) -> list[AgentResult]:
        labels = self._sampled_labels(admissible, k=k, render_seed=render_seed)
        return [parse_response(self._raw(label), admissible) for label in labels]

    def _sampled_labels(self, admissible: Sequence[str], *, k: int, render_seed: int) -> list[str]:
        if k <= 0:
            return []
        if self._sample_sequence is not None:
            seq = self._sample_sequence
            return [seq[i % len(seq)] for i in range(k)]
        if self._sample_distribution is not None:
            rng = random.Random(derive_seed(render_seed, "stub:sample"))
            labels, weights = zip(*self._sample_distribution, strict=True)
            return rng.choices(list(labels), weights=list(weights), k=k)
        return [self._default_label(admissible)] * k


__all__ = ["StubAdapter"]
