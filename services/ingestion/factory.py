"""Factory for resolving a data source by its string identifier."""
from __future__ import annotations

from services.ingestion.base import PriceDataSource
from services.ingestion.crypto_source import CryptoDataSource
from services.ingestion.sample_source import SampleDataSource
from services.ingestion.stock_source import StockDataSource

_REGISTRY = {
    "sample": SampleDataSource,
    "yfinance": StockDataSource,
    "coingecko": CryptoDataSource,
}


def get_data_source(name: str) -> PriceDataSource:
    """Return an instantiated data source for ``name``.

    Raises:
        ValueError: if the source name is unknown.
    """
    key = name.lower().strip()
    if key not in _REGISTRY:
        raise ValueError(
            f"Unknown data source '{name}'. Valid options: {sorted(_REGISTRY)}"
        )
    return _REGISTRY[key]()


def available_sources() -> list[str]:
    return sorted(_REGISTRY)
