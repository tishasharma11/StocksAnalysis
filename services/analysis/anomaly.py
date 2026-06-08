"""Anomaly detection.

Implements several complementary detectors and combines them into an ensemble:

1. Rolling Z-score   - flags points far from the local rolling mean (in std units).
2. IQR / Tukey fence - flags returns outside [Q1 - k*IQR, Q3 + k*IQR].
3. STL residual      - seasonal-trend decomposition; flags large residuals.
4. Isolation Forest  - unsupervised ML on a small feature matrix.

A point is reported as an anomaly when it is flagged by the ensemble vote, and
severity is derived from how many detectors agree plus the rolling z-score.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from backend.app.core.logging_config import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class AnomalyConfig:
    """Tunable parameters for the detection ensemble."""

    window: int = 20
    zscore_threshold: float = 3.0
    iqr_multiplier: float = 1.5
    contamination: float = 0.02
    min_votes: int = 1  # detectors that must agree to flag an anomaly


def _rolling_zscore_flags(
    frame: pd.DataFrame, cfg: AnomalyConfig
) -> tuple[pd.Series, pd.Series]:
    """Flag points whose rolling z-score exceeds the threshold."""
    close = frame["close"].astype(float)
    roll_mean = close.rolling(cfg.window, min_periods=2).mean()
    roll_std = close.rolling(cfg.window, min_periods=2).std(ddof=0)
    zscore = (close - roll_mean) / roll_std.replace(0, np.nan)
    zscore = zscore.fillna(0.0)
    flags = zscore.abs() >= cfg.zscore_threshold
    return flags, zscore


def _iqr_flags(frame: pd.DataFrame, cfg: AnomalyConfig) -> pd.Series:
    """Flag returns outside the Tukey fence."""
    returns = frame["close"].astype(float).pct_change().fillna(0.0)
    q1, q3 = returns.quantile(0.25), returns.quantile(0.75)
    iqr = q3 - q1
    lower = q1 - cfg.iqr_multiplier * iqr
    upper = q3 + cfg.iqr_multiplier * iqr
    return (returns < lower) | (returns > upper)


def _stl_flags(frame: pd.DataFrame, cfg: AnomalyConfig) -> pd.Series:
    """Flag points with large STL-decomposition residuals."""
    close = frame["close"].astype(float)
    index = frame.index
    # STL needs at least two full periods. Fall back gracefully if too short.
    period = max(cfg.window // 2, 2)
    if len(close) < 2 * period + 1:
        return pd.Series(False, index=index)

    try:
        from statsmodels.tsa.seasonal import STL

        result = STL(close.to_numpy(), period=period, robust=True).fit()
        resid = pd.Series(result.resid, index=index)
        resid_std = resid.std(ddof=0)
        if resid_std == 0 or np.isnan(resid_std):
            return pd.Series(False, index=index)
        return resid.abs() >= cfg.zscore_threshold * resid_std
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("STL decomposition skipped: %s", exc)
        return pd.Series(False, index=index)


def _isolation_forest_flags(frame: pd.DataFrame, cfg: AnomalyConfig) -> pd.Series:
    """Flag points via an unsupervised Isolation Forest on return/vol features."""
    index = frame.index
    close = frame["close"].astype(float)
    returns = close.pct_change().fillna(0.0)
    vol = returns.rolling(cfg.window, min_periods=2).std(ddof=0).fillna(0.0)
    features = np.column_stack([returns.to_numpy(), vol.to_numpy()])

    if len(features) < 10:
        return pd.Series(False, index=index)

    try:
        from sklearn.ensemble import IsolationForest

        model = IsolationForest(
            contamination=cfg.contamination,
            random_state=42,
            n_estimators=200,
        )
        preds = model.fit_predict(features)  # -1 == anomaly
        return pd.Series(preds == -1, index=index)
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Isolation Forest skipped: %s", exc)
        return pd.Series(False, index=index)


def detect_anomalies(
    frame: pd.DataFrame, cfg: AnomalyConfig | None = None
) -> pd.DataFrame:
    """Run the full ensemble and annotate the frame with anomaly metadata.

    Adds columns: ``zscore``, ``is_anomaly``, ``anomaly_score`` (0-1),
    ``anomaly_methods`` (comma-separated names), ``severity``.
    """
    cfg = cfg or AnomalyConfig()
    if frame.empty:
        raise ValueError("Cannot detect anomalies on an empty frame")

    out = frame.copy()

    zscore_flags, zscore = _rolling_zscore_flags(out, cfg)
    detectors: dict[str, pd.Series] = {
        "rolling_zscore": zscore_flags,
        "iqr": _iqr_flags(out, cfg),
        "stl_residual": _stl_flags(out, cfg),
        "isolation_forest": _isolation_forest_flags(out, cfg),
    }

    vote_frame = pd.DataFrame(detectors).astype(bool)
    votes = vote_frame.sum(axis=1)
    n_detectors = vote_frame.shape[1]

    out["zscore"] = zscore
    out["is_anomaly"] = votes >= cfg.min_votes
    out["anomaly_score"] = (votes / n_detectors).round(4)
    out["anomaly_methods"] = vote_frame.apply(
        lambda r: ",".join([name for name, hit in r.items() if hit]), axis=1
    )
    out["severity"] = [
        _severity(v, z) for v, z in zip(votes, zscore.abs())
    ]

    logger.info(
        "Anomaly detection complete: %d / %d points flagged",
        int(out["is_anomaly"].sum()),
        len(out),
    )
    return out


def _severity(votes: int, abs_z: float) -> str:
    """Map detector agreement + z-score magnitude to a severity label."""
    if votes == 0:
        return "none"
    if votes >= 3 or abs_z >= 5:
        return "high"
    if votes == 2 or abs_z >= 3.5:
        return "medium"
    return "low"
