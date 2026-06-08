"""Abstract base class defining the data-source contract.

Every concrete source (equities, crypto, synthetic) returns a normalized
DataFrame with a UTC ``DatetimeIndex`` and at minimum a ``close`` column, so
the downstream analysis layer is fully source-agnostic.
"""
from __future__ import annotations

import abc

import pandas as pd

REQUIRED_COLUMNS = ["close"]


class PriceDataSource(abc.ABC):
    """Contract for any source that yields historical price series."""

    #: Human-readable identifier, e.g. "yfinance".
    name: str = "base"
    #: "stock" or "crypto".
    asset_type: str = "stock"

    @abc.abstractmethod
    def fetch(self, symbol: str, *, lookback_days: int = 365) -> pd.DataFrame:
        """Fetch a normalized OHLC(V) frame for ``symbol``.

        Returns:
            A DataFrame indexed by timestamp containing at least a ``close``
            column, sorted ascending by time.
        """

    @staticmethod
    def _validate(frame: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """Validate and normalize a fetched frame; raise on malformed data."""
        if frame is None or frame.empty:
            raise ValueError(f"No data returned for symbol '{symbol}'")

        missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
        if missing:
            raise ValueError(f"Source returned frame missing columns {missing}")

        if not isinstance(frame.index, pd.DatetimeIndex):
            raise ValueError("Source frame must be indexed by a DatetimeIndex")

        frame = frame[~frame.index.duplicated(keep="last")].sort_index()
        frame = frame.dropna(subset=["close"])
        if frame.empty:
            raise ValueError(f"All rows for '{symbol}' were null after cleaning")
        return frame
