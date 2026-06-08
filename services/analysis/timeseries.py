"""Time series feature engineering.

Transforms a raw price series into the analytical features used by the anomaly
detectors and the Tableau dashboard: returns, rolling statistics, volatility,
and Bollinger-style bounds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def enrich_timeseries(frame: pd.DataFrame, *, window: int = 20) -> pd.DataFrame:
    """Add time series analytical features to a price frame.

    Args:
        frame: DataFrame indexed by timestamp with a ``close`` column.
        window: Rolling window length (periods) for moving statistics.

    Returns:
        A copy of ``frame`` with engineered feature columns added.
    """
    if "close" not in frame.columns:
        raise ValueError("frame must contain a 'close' column")
    if window < 2:
        raise ValueError("window must be >= 2")

    out = frame.copy()
    close = out["close"].astype(float)

    # Simple and log returns.
    out["daily_return"] = close.pct_change()
    out["log_return"] = np.log(close).diff()

    # Rolling location and scale.
    out["rolling_mean"] = close.rolling(window=window, min_periods=2).mean()
    out["rolling_std"] = close.rolling(window=window, min_periods=2).std(ddof=0)

    # Annualized rolling volatility from log returns (252 trading days).
    out["volatility"] = out["log_return"].rolling(
        window=window, min_periods=2
    ).std(ddof=0) * np.sqrt(252)

    # Bollinger-style bounds (2 std) — handy for the dashboard.
    out["upper_band"] = out["rolling_mean"] + 2 * out["rolling_std"]
    out["lower_band"] = out["rolling_mean"] - 2 * out["rolling_std"]

    return out


def summarize(frame: pd.DataFrame) -> dict[str, float]:
    """Return high-level descriptive statistics for reporting."""
    close = frame["close"].astype(float)
    returns = frame.get("daily_return")
    return {
        "observations": int(len(frame)),
        "start_price": float(close.iloc[0]),
        "end_price": float(close.iloc[-1]),
        "min_price": float(close.min()),
        "max_price": float(close.max()),
        "total_return_pct": float((close.iloc[-1] / close.iloc[0] - 1) * 100),
        "mean_daily_return_pct": float(returns.mean() * 100) if returns is not None else 0.0,
        "daily_volatility_pct": float(returns.std(ddof=0) * 100) if returns is not None else 0.0,
    }
