"""Decision-application transforms (Oracle Design v1 sec.4/sec.5, Roadmap E-1) — Phase 4B.

For every canonical decision label in ``A_t`` this module provides a
**leakage-safe** transform: it learns its parameters from a train
:class:`~aura_proto.oracle.leakage.DataView` only and applies them to any fold,
producing a numeric feature block the downstream model can consume. Every
data-dependent statistic (means, encoder maps, scaler parameters, thresholds) is
fit on train rows exclusively — the train/test isolation invariant of Oracle
Design v1 sec.5 (guarded in Phase 4A).

The operations are **parameter-frozen** (Oracle Design v1 sec.4): hyperparameters
are fixed, not tuned, so ``A_t`` is finite and correctness is well-defined. A
transform may also report a row mask (e.g. ``drop_rows``/``remove_rows``) or emit
zero columns (``drop_column``/``drop``); the pipeline assembler honours both.

Nothing here trains the downstream model or computes ``Q`` — that is the
downstream procedure (E-2). These transforms only realise a decision on the data.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

import numpy as np
from sklearn.impute import KNNImputer
from sklearn.preprocessing import (
    MinMaxScaler,
    OneHotEncoder,
    OrdinalEncoder,
    PowerTransformer,
    QuantileTransformer,
    StandardScaler,
)

from aura_proto.common.schemas import DecisionType

if TYPE_CHECKING:  # pragma: no cover - typing only
    from aura_proto.oracle.leakage import DataView

_NAN_CATEGORY = "__nan__"
_QUANTILE_SEED = 0  # fixed; QuantileTransformer subsampling is then deterministic


# --- column helpers -----------------------------------------------------------


def _coerce_float(value: Any) -> float:
    """Float-coerce a value; non-numeric (or missing) → ``nan``.

    Leniency matters for ``leave_as_numeric`` applied to a genuinely non-numeric
    categorical: it degrades to a constant (uninformative) column — the correct
    "poor" outcome — rather than crashing.
    """
    if value is None:
        return np.nan
    try:
        return float(value)
    except (TypeError, ValueError):
        return np.nan


def _floats(view: DataView, feature: str) -> np.ndarray:
    """Feature values as a float array with ``nan`` for missing/non-numeric."""
    return np.array([_coerce_float(v) for v in view.column(feature)], dtype=float)


def _strings(view: DataView, feature: str) -> np.ndarray:
    """Feature values as a 2-D string array (sklearn encoder shape), missing → sentinel."""
    raw = view.column(feature)
    return np.array([[_NAN_CATEGORY if v is None else str(v)] for v in raw], dtype=object)


def _present(values: np.ndarray) -> np.ndarray:
    return values[~np.isnan(values)]


def _mean_impute(values: np.ndarray, fill: float) -> np.ndarray:
    out = values.copy()
    out[np.isnan(out)] = fill
    return out


class DecisionTransform(ABC):
    """A parameter-frozen, leakage-safe realisation of one ``A_t`` decision."""

    decision_type: DecisionType
    label: str

    @abstractmethod
    def fit(self, train: DataView, feature: str, *, target: str | None = None) -> Any:
        """Learn the transform's state from the train view only."""

    @abstractmethod
    def apply(self, state: Any, view: DataView, feature: str) -> np.ndarray:
        """Apply ``state`` to ``view``; return a ``(n_rows, k)`` float block."""

    def row_mask(self, state: Any, view: DataView, feature: str) -> np.ndarray | None:
        """Optional boolean keep-mask over rows (``None`` ⇒ keep all)."""
        return None


# --- imputation ---------------------------------------------------------------


class _Imputer(DecisionTransform):
    decision_type = DecisionType.IMPUTATION


class MeanImpute(_Imputer):
    label = "mean"

    def fit(self, train, feature, *, target=None):
        present = _present(_floats(train, feature))
        return float(present.mean()) if present.size else 0.0

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), state).reshape(-1, 1)


class MedianImpute(_Imputer):
    label = "median"

    def fit(self, train, feature, *, target=None):
        present = _present(_floats(train, feature))
        return float(np.median(present)) if present.size else 0.0

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), state).reshape(-1, 1)


class ModeImpute(_Imputer):
    label = "mode"

    def fit(self, train, feature, *, target=None):
        raw = [v for v in train.column(feature) if v is not None]
        if not raw:
            return 0.0
        # Most frequent; ties broken by value for determinism.
        counts: dict[Any, int] = {}
        for v in raw:
            counts[v] = counts.get(v, 0) + 1
        return float(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0])

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), state).reshape(-1, 1)


class ConstantSentinelImpute(_Imputer):
    label = "constant_sentinel"
    _SENTINEL = 0.0  # frozen constant; paired with a missingness indicator

    def fit(self, train, feature, *, target=None):
        return None

    def apply(self, state, view, feature):
        values = _floats(view, feature)
        missing = np.isnan(values).astype(float)
        filled = _mean_impute(values, self._SENTINEL)
        return np.column_stack([filled, missing])


class ModelBasedImpute(_Imputer):
    label = "model_based"
    _K = 5  # fixed neighbours (Oracle Design v1 §4 "fixed k")

    def _matrix(
        self, view: DataView, feature: str, *, target: str | None
    ) -> tuple[np.ndarray, list[str]]:
        # Helpers are other *feature* columns only — never the target (no leakage).
        helpers = [
            c
            for c in view.column_names
            if c not in (feature, target)
            and all(v is None or isinstance(v, (int, float)) for v in view.column(c))
        ]
        cols = [_floats(view, feature)] + [_floats(view, c) for c in helpers]
        return np.column_stack(cols), helpers

    def fit(self, train, feature, *, target=None):
        matrix, helpers = self._matrix(train, feature, target=target)
        imputer = KNNImputer(n_neighbors=min(self._K, max(1, matrix.shape[0] - 1)))
        imputer.fit(matrix)
        return imputer, helpers

    def apply(self, state, view, feature):
        imputer, helpers = state
        cols = [_floats(view, feature)] + [_floats(view, c) for c in helpers]
        matrix = np.column_stack(cols)
        return imputer.transform(matrix)[:, [0]]


class DropRowsImpute(_Imputer):
    label = "drop_rows"

    def fit(self, train, feature, *, target=None):
        return None

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), 0.0).reshape(-1, 1)

    def row_mask(self, state, view, feature):
        return ~np.isnan(_floats(view, feature))


class DropColumnImpute(_Imputer):
    label = "drop_column"

    def fit(self, train, feature, *, target=None):
        return None

    def apply(self, state, view, feature):
        return np.empty((view.n_rows, 0), dtype=float)


# --- encoding -----------------------------------------------------------------


class _Encoder(DecisionTransform):
    decision_type = DecisionType.ENCODING


class OneHotEncode(_Encoder):
    label = "one_hot"

    def fit(self, train, feature, *, target=None):
        enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
        enc.fit(_strings(train, feature))
        return enc

    def apply(self, state, view, feature):
        return state.transform(_strings(view, feature)).astype(float)


class OrdinalEncode(_Encoder):
    label = "ordinal"

    def fit(self, train, feature, *, target=None):
        enc = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        enc.fit(_strings(train, feature))
        return enc

    def apply(self, state, view, feature):
        return state.transform(_strings(view, feature)).astype(float)


class TargetEncode(_Encoder):
    label = "target"
    _SMOOTHING = 10.0  # fixed smoothing (Oracle Design v1 §4)

    def fit(self, train, feature, *, target=None):
        if target is None:
            raise ValueError("target encoding requires a target column")
        cats = [v if v is not None else _NAN_CATEGORY for v in train.column(feature)]
        y = _floats(train, target)
        global_mean = float(np.nanmean(y)) if y.size else 0.0
        sums: dict[Any, float] = {}
        counts: dict[Any, int] = {}
        for cat, yi in zip(cats, y, strict=True):
            if np.isnan(yi):
                continue
            sums[cat] = sums.get(cat, 0.0) + yi
            counts[cat] = counts.get(cat, 0) + 1
        smoothed = {
            cat: (sums[cat] + self._SMOOTHING * global_mean) / (counts[cat] + self._SMOOTHING)
            for cat in counts
        }
        return smoothed, global_mean

    def apply(self, state, view, feature):
        smoothed, global_mean = state
        cats = [v if v is not None else _NAN_CATEGORY for v in view.column(feature)]
        return np.array([smoothed.get(c, global_mean) for c in cats], dtype=float).reshape(-1, 1)


class FrequencyEncode(_Encoder):
    label = "frequency"

    def fit(self, train, feature, *, target=None):
        cats = [v if v is not None else _NAN_CATEGORY for v in train.column(feature)]
        n = len(cats) or 1
        counts: dict[Any, int] = {}
        for c in cats:
            counts[c] = counts.get(c, 0) + 1
        return {c: counts[c] / n for c in counts}

    def apply(self, state, view, feature):
        cats = [v if v is not None else _NAN_CATEGORY for v in view.column(feature)]
        return np.array([state.get(c, 0.0) for c in cats], dtype=float).reshape(-1, 1)


class LeaveAsNumeric(_Encoder):
    label = "leave_as_numeric"

    def fit(self, train, feature, *, target=None):
        present = _present(_floats(train, feature))
        return float(present.mean()) if present.size else 0.0

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), state).reshape(-1, 1)


# --- numeric transform / scaling ----------------------------------------------


class _NumericTransform(DecisionTransform):
    decision_type = DecisionType.TRANSFORM

    def _train_mean(self, train: DataView, feature: str) -> float:
        present = _present(_floats(train, feature))
        return float(present.mean()) if present.size else 0.0


class TransformNone(_NumericTransform):
    label = "none"

    def fit(self, train, feature, *, target=None):
        return self._train_mean(train, feature)

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), state).reshape(-1, 1)


class Standardize(_NumericTransform):
    label = "standardize"

    def fit(self, train, feature, *, target=None):
        mean = self._train_mean(train, feature)
        scaler = StandardScaler().fit(_mean_impute(_floats(train, feature), mean).reshape(-1, 1))
        return mean, scaler

    def apply(self, state, view, feature):
        mean, scaler = state
        return scaler.transform(_mean_impute(_floats(view, feature), mean).reshape(-1, 1))


class MinMax(_NumericTransform):
    label = "min_max"

    def fit(self, train, feature, *, target=None):
        mean = self._train_mean(train, feature)
        scaler = MinMaxScaler().fit(_mean_impute(_floats(train, feature), mean).reshape(-1, 1))
        return mean, scaler

    def apply(self, state, view, feature):
        mean, scaler = state
        return scaler.transform(_mean_impute(_floats(view, feature), mean).reshape(-1, 1))


class LogTransform(_NumericTransform):
    label = "log"

    def fit(self, train, feature, *, target=None):
        mean = self._train_mean(train, feature)
        present = _present(_floats(train, feature))
        tmin = float(present.min()) if present.size else 0.0
        shift = 0.0 if tmin > 0 else (1.0 - tmin)  # canonical shift if not strictly positive
        return mean, shift

    def apply(self, state, view, feature):
        mean, shift = state
        values = _mean_impute(_floats(view, feature), mean) + shift
        return np.log(np.clip(values, 1e-9, None)).reshape(-1, 1)


class PowerTransform(_NumericTransform):
    label = "power"

    def fit(self, train, feature, *, target=None):
        mean = self._train_mean(train, feature)
        pt = PowerTransformer(method="yeo-johnson", standardize=True)
        pt.fit(_mean_impute(_floats(train, feature), mean).reshape(-1, 1))
        return mean, pt

    def apply(self, state, view, feature):
        mean, pt = state
        return pt.transform(_mean_impute(_floats(view, feature), mean).reshape(-1, 1))


class QuantileTransform(_NumericTransform):
    label = "quantile"

    def fit(self, train, feature, *, target=None):
        mean = self._train_mean(train, feature)
        col = _mean_impute(_floats(train, feature), mean).reshape(-1, 1)
        qt = QuantileTransformer(
            n_quantiles=min(1000, max(2, col.shape[0])),
            output_distribution="normal",
            random_state=_QUANTILE_SEED,
        )
        qt.fit(col)
        return mean, qt

    def apply(self, state, view, feature):
        mean, qt = state
        return qt.transform(_mean_impute(_floats(view, feature), mean).reshape(-1, 1))


# --- outlier handling ---------------------------------------------------------


class _Outlier(DecisionTransform):
    decision_type = DecisionType.OUTLIER

    def _bounds(self, train: DataView, feature: str) -> tuple[float, float, float]:
        present = _present(_floats(train, feature))
        if not present.size:
            return 0.0, 0.0, 0.0
        lo, hi = np.percentile(present, [1, 99])
        return float(present.mean()), float(lo), float(hi)


class OutlierKeep(_Outlier):
    label = "keep"

    def fit(self, train, feature, *, target=None):
        return self._bounds(train, feature)[0]

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), state).reshape(-1, 1)


class Winsorize(_Outlier):
    label = "winsorize"

    def fit(self, train, feature, *, target=None):
        return self._bounds(train, feature)

    def apply(self, state, view, feature):
        mean, lo, hi = state
        return np.clip(_mean_impute(_floats(view, feature), mean), lo, hi).reshape(-1, 1)


class RemoveRows(_Outlier):
    label = "remove_rows"

    def fit(self, train, feature, *, target=None):
        return self._bounds(train, feature)

    def apply(self, state, view, feature):
        mean, _lo, _hi = state
        return _mean_impute(_floats(view, feature), mean).reshape(-1, 1)

    def row_mask(self, state, view, feature):
        _mean, lo, hi = state
        values = _floats(view, feature)
        return ~((values < lo) | (values > hi)) | np.isnan(values)


class OutlierTransform(_Outlier):
    label = "transform"

    def fit(self, train, feature, *, target=None):
        return self._bounds(train, feature)[0]

    def apply(self, state, view, feature):
        values = _mean_impute(_floats(view, feature), state)
        return (np.sign(values) * np.log1p(np.abs(values))).reshape(-1, 1)


# --- type inference / treat-as ------------------------------------------------


class _TypeInference(DecisionTransform):
    decision_type = DecisionType.TYPE_INFERENCE


class AsNumeric(_TypeInference):
    label = "numeric"

    def fit(self, train, feature, *, target=None):
        present = _present(_floats(train, feature))
        return float(present.mean()) if present.size else 0.0

    def apply(self, state, view, feature):
        return _mean_impute(_floats(view, feature), state).reshape(-1, 1)


class AsCategorical(_TypeInference):
    label = "categorical"

    def fit(self, train, feature, *, target=None):
        enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
        enc.fit(_strings(train, feature))
        return enc

    def apply(self, state, view, feature):
        return state.transform(_strings(view, feature)).astype(float)


class AsDatetime(_TypeInference):
    label = "datetime"

    def fit(self, train, feature, *, target=None):
        # Treat values as parseable timestamps; non-date columns carry no signal,
        # which is the correct (poor) outcome for misapplied datetime inference.
        parseable = all(
            isinstance(v, str) and _is_isodate(v) for v in train.column(feature) if v is not None
        )
        return parseable

    def apply(self, state, view, feature):
        parseable = state
        if not parseable:
            return np.zeros((view.n_rows, 1), dtype=float)
        epochs = [_isodate_epoch(v) if isinstance(v, str) else 0.0 for v in view.column(feature)]
        return np.array(epochs, dtype=float).reshape(-1, 1)


class AsBoolean(_TypeInference):
    label = "boolean"

    def fit(self, train, feature, *, target=None):
        present = _present(_floats(train, feature))
        return float(np.median(present)) if present.size else 0.0

    def apply(self, state, view, feature):
        values = _mean_impute(_floats(view, feature), state)
        return (values > state).astype(float).reshape(-1, 1)


class AsDrop(_TypeInference):
    label = "drop"

    def fit(self, train, feature, *, target=None):
        return None

    def apply(self, state, view, feature):
        return np.empty((view.n_rows, 0), dtype=float)


def _is_isodate(value: str) -> bool:
    from datetime import date

    try:
        date.fromisoformat(value[:10])
    except ValueError:
        return False
    return True


def _isodate_epoch(value: str) -> float:
    from datetime import date

    try:
        d = date.fromisoformat(value[:10])
    except ValueError:
        return 0.0
    return float(d.toordinal())


# --- registry -----------------------------------------------------------------

_TRANSFORM_CLASSES: tuple[type[DecisionTransform], ...] = (
    MeanImpute,
    MedianImpute,
    ModeImpute,
    ConstantSentinelImpute,
    ModelBasedImpute,
    DropRowsImpute,
    DropColumnImpute,
    OneHotEncode,
    OrdinalEncode,
    TargetEncode,
    FrequencyEncode,
    LeaveAsNumeric,
    TransformNone,
    Standardize,
    MinMax,
    LogTransform,
    PowerTransform,
    QuantileTransform,
    OutlierKeep,
    Winsorize,
    RemoveRows,
    OutlierTransform,
    AsNumeric,
    AsCategorical,
    AsDatetime,
    AsBoolean,
    AsDrop,
)

_REGISTRY: dict[tuple[DecisionType, str], type[DecisionTransform]] = {
    (cls.decision_type, cls.label): cls for cls in _TRANSFORM_CLASSES
}


def build_transform(decision_type: DecisionType, label: str) -> DecisionTransform:
    """Instantiate the leakage-safe transform for ``(decision_type, label)``."""
    try:
        return _REGISTRY[(decision_type, label)]()
    except KeyError:
        raise KeyError(f"no transform registered for {decision_type.value}/{label}") from None


def has_transform(decision_type: DecisionType, label: str) -> bool:
    return (decision_type, label) in _REGISTRY


__all__ = [
    "DecisionTransform",
    "build_transform",
    "has_transform",
]
