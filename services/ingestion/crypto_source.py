"""Cryptocurrency data source backed by the public CoinGecko REST API.

No API key required for the free tier. Symbols use CoinGecko coin ids
(e.g. "bitcoin", "ethereum", "solana").
"""
from __future__ import annotations

import pandas as pd
import requests

from backend.app.core.config import get_settings
from backend.app.core.logging_config import get_logger
from services.ingestion.base import PriceDataSource

logger = get_logger(__name__)

_BASE_URL = "https://api.coingecko.com/api/v3"


class CryptoDataSource(PriceDataSource):
    """Fetch historical daily crypto prices from CoinGecko."""

    name = "coingecko"
    asset_type = "crypto"

    def __init__(self, vs_currency: str = "usd") -> None:
        self._vs_currency = vs_currency
        self._timeout = get_settings().request_timeout_seconds

    def fetch(self, symbol: str, *, lookback_days: int = 365) -> pd.DataFrame:
        coin_id = symbol.lower()
        url = f"{_BASE_URL}/coins/{coin_id}/market_chart"
        params = {"vs_currency": self._vs_currency, "days": str(lookback_days)}

        logger.info("Fetching %s from CoinGecko (days=%s)", coin_id, lookback_days)
        try:
            resp = requests.get(url, params=params, timeout=self._timeout)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError(f"CoinGecko request failed for '{symbol}': {exc}") from exc

        payload = resp.json()
        prices = payload.get("prices")
        if not prices:
            raise ValueError(f"CoinGecko returned no prices for '{symbol}'")

        frame = pd.DataFrame(prices, columns=["ts_ms", "close"])
        frame["ts"] = pd.to_datetime(frame["ts_ms"], unit="ms")
        frame = frame.drop(columns="ts_ms").set_index("ts")
        frame.index.name = "ts"
        return self._validate(frame, symbol)
