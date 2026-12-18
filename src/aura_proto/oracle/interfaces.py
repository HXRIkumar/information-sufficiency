"""Oracle component interfaces (Oracle Design v1 sec.1 / sec.5) — Phase 4A.

Abstract contracts for the parts of the oracle that **Phase 4B** will implement:
the downstream procedure 𝔇 that produces the quality functional ``Q``, and the
metric used to score a fitted downstream model. Phase 4A defines the shapes only;
there are no implementations and nothing is executed. Concrete estimators
(HistGradientBoosting, RandomForest) and metrics (balanced accuracy, macro F1)
arrive in 4B alongside the dependency decision (docs/questions.md).

Any data-dependent fitting an implementation performs **must** go through the
leakage guard (:mod:`aura_proto.oracle.leakage`); these interfaces are written so
a `Q` is only ever produced from a (train, test) fold pair, never the full data.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.common.schemas import DecisionType
    from aura_proto.datasets.manager import Dataset
    from aura_proto.oracle.leakage import Fold


@runtime_checkable
class Metric(Protocol):
    """Scores predictions against targets; higher is better (Oracle Design v1 sec.5)."""

    name: str

    def score(self, y_true: tuple, y_pred: tuple) -> float: ...


class DownstreamProcedure(ABC):
    """The fixed downstream procedure 𝔇 (model family + protocol + metric).

    Implementations (Phase 4B) evaluate the held-out quality ``Q`` of applying a
    decision within the reference pipeline, fitting every data-dependent step on
    the train fold only (via the leakage guard). Phase 4A exposes the contract but
    refuses to run.
    """

    family: str

    @abstractmethod
    def evaluate(
        self,
        dataset: Dataset,
        decision_type: DecisionType,
        feature: str,
        decision_label: str,
        fold: Fold,
        *,
        seed: int,
    ) -> float:
        """Held-out quality ``Q`` of ``decision_label`` on one fold/seed (Phase 4B)."""


class NotImplementedDownstream(DownstreamProcedure):
    """A placeholder 𝔇 that makes the Phase 4A boundary explicit and safe.

    Instantiating it is fine (the skeleton may hold a reference); calling
    :meth:`evaluate` raises, guaranteeing no scoring happens before Phase 4B.
    """

    family = "not_implemented"

    def evaluate(
        self,
        dataset: Dataset,
        decision_type: DecisionType,
        feature: str,
        decision_label: str,
        fold: Fold,
        *,
        seed: int,
    ) -> float:
        raise NotImplementedError(
            "downstream scoring (Q) is implemented in Phase 4B; "
            "Phase 4A provides interfaces and the leakage guard only"
        )


__all__ = ["DownstreamProcedure", "Metric", "NotImplementedDownstream"]
