"""Exporter that writes a clean, Tableau-friendly CSV extract.

Tableau connects to this flat file (or the SQLite/Postgres DB directly). The
schema is intentionally denormalized and tidy so it drops straight onto a
Tableau canvas with no reshaping.
"""
from __future__ import annotations

import os

import pandas as pd

from backend.app.core.config import get_settings
from backend.app.core.logging_config import get_logger

logger = get_logger(__name__)

_EXPORT_COLUMNS = [
    "ts",
    "symbol",
    "asset_type",
    "close",
    "daily_return",
    "rolling_mean",
    "rolling_std",
    "upper_band",
    "lower_band",
    "volatility",
    "zscore",
    "is_anomaly",
    "anomaly_score",
    "anomaly_methods",
    "severity",
]


def export_for_tableau(
    frame: pd.DataFrame,
    *,
    symbol: str,
    asset_type: str,
    export_dir: str | None = None,
) -> str:
    """Write the analyzed frame to a tidy CSV and return the file path."""
    export_dir = export_dir or get_settings().export_dir
    os.makedirs(export_dir, exist_ok=True)

    out = frame.copy()
    out.index.name = "ts"
    out = out.reset_index()
    out["symbol"] = symbol
    out["asset_type"] = asset_type

    for col in _EXPORT_COLUMNS:
        if col not in out.columns:
            out[col] = pd.NA

    out = out[_EXPORT_COLUMNS]
    path = os.path.join(export_dir, f"{symbol}_anomalies.csv")
    out.to_csv(path, index=False)
    logger.info("Exported Tableau extract -> %s (%d rows)", path, len(out))
    return path
