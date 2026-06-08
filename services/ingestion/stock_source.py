"""Equities data source backed by Yahoo Finance via the ``yfinance`` library."""
from __future__ import annotations

import pandas as pd

from backend.app.core.logging_config import get_logger
from services.ingestion.base import PriceDataSource

logger = get_logger(__name__)


class StockDataSource(PriceDataSource):
    """Fetch historical daily OHLCV equities data from Yahoo Finance."""

    name = "yfinance"
    asset_type = "stock"

    def fetch(self, symbol: str, *, lookback_days: int = 365) -> pd.DataFrame:
        try:
            import yfinance as yf  # imported lazily so the dep is optional
        except ImportError as exc:  # pragma: no cover - environment guard
            raise RuntimeError(
                "yfinance is not installed. Run `pip install yfinance` "
                "or use the 'sample' source."
            ) from exc

        period = f"{max(lookback_days, 5)}d"
        logger.info("Fetching %s from Yahoo Finance (period=%s)", symbol, period)

        ticker = yf.Ticker(symbol)
        raw = ticker.history(period=period, interval="1d", auto_adjust=True)

        if raw is None or raw.empty:
            raise ValueError(f"Yahoo Finance returned no data for '{symbol}'")

        frame = raw.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )[["open", "high", "low", "close", "volume"]]
        frame.index = pd.to_datetime(frame.index, utc=True).tz_localize(None)
        frame.index.name = "ts"
        return self._validate(frame, symbol)
