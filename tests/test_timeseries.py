"""Unit tests for the time series feature-engineering module."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from services.analysis.timeseries import enrich_timeseries, summarize


@pytest.fixture
def price_frame() -> pd.DataFrame:
    dates = pd.date_range("2023-01-01", periods=60, freq="D")
    prices = 100 + np.cumsum(np.random.default_rng(0).normal(0, 1, 60))
    return pd.DataFrame({"close": prices}, index=dates)


def test_enrich_adds_expected_columns(price_frame: pd.DataFrame) -> None:
    out = enrich_timeseries(price_frame, window=10)
    for col in ["daily_return", "log_return", "rolling_mean", "rolling_std",
                "volatility", "upper_band", "lower_band"]:
        assert col in out.columns


def test_enrich_does_not_mutate_input(price_frame: pd.DataFrame) -> None:
    original_cols = list(price_frame.columns)
    enrich_timeseries(price_frame, window=10)
    assert list(price_frame.columns) == original_cols


def test_enrich_rejects_missing_close() -> None:
    bad = pd.DataFrame({"price": [1, 2, 3]})
    with pytest.raises(ValueError):
        enrich_timeseries(bad)


def test_enrich_rejects_small_window(price_frame: pd.DataFrame) -> None:
    with pytest.raises(ValueError):
        enrich_timeseries(price_frame, window=1)


def test_summary_keys(price_frame: pd.DataFrame) -> None:
    enriched = enrich_timeseries(price_frame, window=10)
    summary = summarize(enriched)
    assert summary["observations"] == 60
    assert "total_return_pct" in summary
