"""Repeated elicitation + self-consistency capture (E2) — Phase 5B pilot plumbing.

Two confidence signals are captured per ``(instance, level)`` (Pilot Spec §5),
kept side by side without picking a headline (that is Q9, pilot-deferred):

1. the **verbalized** numeric confidence from the single-shot decision pass
   (stored on :attr:`ElicitationRecord.confidence`);
2. a **self-consistency dispersion** measure over a separate sampling pass of ``k``
   draws (agreement fraction + normalized entropy), computed here from the sampled
   decision labels stored on :attr:`ElicitationRecord.self_consistency_samples`.

Per assumption **A-PILOT-1** the decision pass is single-shot at ``temperature=0``
while the sampling pass would use ``temperature>0`` on a live model; offline,
sampling is driven by an injected adapter (see :class:`SupportsSampling` and
``pilot.testing.StubAdapter``), so dispersion is deterministically checkable.

This module is measurement-side: it imports no ``oracle``/``labeling`` code.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Sequence

    from aura_proto.agents.interface import AgentAdapter, AgentResult

# Sentinel stored in ``ElicitationRecord.self_consistency_samples`` (a ``list[str]``)
# for a sampled draw that did not parse to an admissible label. The empty string is
# never a member of any ``A_t``, so it is an unambiguous "unparsed" marker that still
# round-trips through the frozen schema without a schema change.
UNPARSED = ""


@runtime_checkable
class SupportsSampling(Protocol):
    """Optional capability: draw ``k`` decisions for the self-consistency pass.

    Adapters that can produce a controlled/temperature>0 distribution implement
    this; adapters that cannot fall back to repeated single-shot ``decide`` calls
    (see :func:`draw_samples`). Keeping it a separate protocol leaves the frozen
    :class:`~aura_proto.agents.interface.AgentAdapter` contract untouched.
    """

    def sample(
        self, prompt: str, admissible: Sequence[str], *, k: int, render_seed: int
    ) -> list[AgentResult]: ...


def draw_samples(
    adapter: AgentAdapter,
    prompt: str,
    admissible: Sequence[str],
    *,
    k: int,
    render_seed: int,
) -> list[AgentResult]:
    """Draw ``k`` sampling-pass decisions from ``adapter``.

    If the adapter implements :class:`SupportsSampling`, its seeded ``sample`` is
    used; otherwise we fall back to ``k`` single-shot ``decide`` calls (a live model
    would set ``temperature>0`` for this pass — A-PILOT-1; deterministic adapters
    return ``k`` identical draws, i.e. dispersion 0). Never raises on parse failure.
    """
    if k <= 0:
        return []
    if isinstance(adapter, SupportsSampling):
        return list(adapter.sample(prompt, admissible, k=k, render_seed=render_seed))
    return [adapter.decide(prompt, admissible) for _ in range(k)]


def sample_labels(samples: Sequence[AgentResult]) -> list[str]:
    """Map sampled results to storable labels (``UNPARSED`` for unparsed draws)."""
    return [r.decision_label if r.decision_label is not None else UNPARSED for r in samples]


@dataclass(frozen=True)
class Dispersion:
    """Self-consistency dispersion over ``k`` sampled decisions.

    ``agreement_fraction`` is the modal label's share of the *parsed* draws;
    ``normalized_entropy`` is the Shannon entropy of the parsed-label distribution
    normalized by ``ln(n_parsed)`` (so it lies in ``[0, 1]``; ``0`` for a single
    parsed draw). The exact estimator/normalization is an engineering default and is
    **not** the headline-signal choice (Q9).
    """

    k: int
    n_parsed: int
    n_unparsed: int
    modal_decision: str | None
    agreement_fraction: float
    entropy: float
    normalized_entropy: float
    distribution: tuple[tuple[str, int], ...]  # (label, count), most frequent first


def self_consistency(samples: Sequence[str | None]) -> Dispersion:
    """Compute :class:`Dispersion` over sampled decision labels (never raises).

    ``UNPARSED``/``None`` draws are counted as ``n_unparsed`` and excluded from the
    label distribution; agreement and entropy are over the parsed draws only.
    """
    labels = [s for s in samples if s is not None and s != UNPARSED]
    k = len(samples)
    n_parsed = len(labels)
    n_unparsed = k - n_parsed
    if n_parsed == 0:
        return Dispersion(
            k=k,
            n_parsed=0,
            n_unparsed=n_unparsed,
            modal_decision=None,
            agreement_fraction=0.0,
            entropy=0.0,
            normalized_entropy=0.0,
            distribution=(),
        )
    counts = Counter(labels)
    # Deterministic order: descending count, then label.
    ordered = tuple(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    modal_decision, modal_count = ordered[0]
    agreement = modal_count / n_parsed
    entropy = -sum((c / n_parsed) * math.log(c / n_parsed) for c in counts.values())
    normalized = entropy / math.log(n_parsed) if n_parsed > 1 else 0.0
    return Dispersion(
        k=k,
        n_parsed=n_parsed,
        n_unparsed=n_unparsed,
        modal_decision=modal_decision,
        agreement_fraction=agreement,
        entropy=entropy,
        normalized_entropy=normalized,
        distribution=ordered,
    )


__all__ = [
    "UNPARSED",
    "Dispersion",
    "SupportsSampling",
    "draw_samples",
    "sample_labels",
    "self_consistency",
]
