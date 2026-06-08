"""Synthetic, deterministic price source.

Generates a geometric-random-walk price series with a handful of injected
shocks. Used for offline development, CI, unit tests, and live demos when no
external API access is available.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from services.ingestion.base import PriceDataSource


class SampleDataSource(PriceDataSource):
    """Reproducible synthetic price generator with injected anomalies."""

    name = "sample"
    asset_type = "stock"

    def __init__(self, seed: int = 42) -> None:
        self._seed = seed

    def fetch(self, symbol: str, *, lookback_days: int = 365) -> pd.DataFrame:
        rng = np.random.default_rng(self._seed + abs(hash(symbol)) % 10_000)

        n = max(lookback_days, 30)
        dates = pd.date_range(end=pd.Timestamp.now().normalize(), periods=n, freq="D")

        # Geometric random walk for the base price path.
        daily_returns = rng.normal(loc=0.0005, scale=0.015, size=n)

        # Inject deterministic shocks (clear, unmistakable anomalies).
        shock_positions = [int(n * 0.25), int(n * 0.55), int(n * 0.8)]
        shock_magnitudes = [-0.12, 0.10, -0.09]
        for pos, mag in zip(shock_positions, shock_magnitudes):
            if 0 <= pos < n:
                daily_returns[pos] += mag

        prices = 100.0 * np.exp(np.cumsum(daily_returns))

        frame = pd.DataFrame(
            {
                "open": prices * (1 - rng.normal(0, 0.002, n)),
                "high": prices * (1 + np.abs(rng.normal(0, 0.004, n))),
                "low": prices * (1 - np.abs(rng.normal(0, 0.004, n))),
                "close": prices,
                "volume": rng.integers(1_000_000, 5_000_000, n),
            },
            index=dates,
        )
        frame.index.name = "ts"
        return self._validate(frame, symbol)
