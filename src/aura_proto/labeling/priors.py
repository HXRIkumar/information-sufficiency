"""Prior rule engine interface (Methodology v1 sec.12, Roadmap F1) — Phase 4.

``a_prior(d)`` is the prior-implied decision derived from schema + semantics
**without** the data, independently of the agent under test (using the model under
test as the prior is prohibited — enforced by this package never importing agent
code). The concrete schema-only rule set wording is **pilot-deferred** (Research
Decisions v1 Q5), so Phase 4 ships the interface plus a placeholder that refuses to
guess. Expert annotations (the other a_prior source) are ingested separately.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.instances.decisions import FeatureContext


class PriorRuleEngine(ABC):
    """Derives ``a_prior`` from schema + semantics only (no data, no agent)."""

    @abstractmethod
    def a_prior(self, ctx: FeatureContext) -> str:
        """Return the prior-implied decision label for a feature's schema context."""


class NotImplementedPriorEngine(PriorRuleEngine):
    """Placeholder engine: the rule wording is pilot-deferred (Q5).

    Constructing it is fine (a labeler may hold a reference); calling
    :meth:`a_prior` raises so no prior is silently invented before Q5 is resolved.
    """

    def a_prior(self, ctx: FeatureContext) -> str:
        raise NotImplementedError(
            "the schema-only a_prior rule set is pilot-deferred (Research Decisions Q5); "
            "supply a concrete PriorRuleEngine or ingest expert annotations"
        )


__all__ = ["NotImplementedPriorEngine", "PriorRuleEngine"]
