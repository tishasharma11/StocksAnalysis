"""Unit tests for the anomaly-detection ensemble."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from services.analysis.anomaly import AnomalyConfig, detect_anomalies


@pytest.fixture
def frame_with_spike() -> pd.DataFrame:
    dates = pd.date_range("2023-01-01", periods=120, freq="D")
    prices = np.full(120, 100.0) + np.random.default_rng(1).normal(0, 0.5, 120)
    prices[60] = 160.0  # unmistakable spike
    return pd.DataFrame({"close": prices}, index=dates)


def test_detects_obvious_spike(frame_with_spike: pd.DataFrame) -> None:
    out = detect_anomalies(frame_with_spike, AnomalyConfig(window=20))
    spike_ts = frame_with_spike.index[60]
    assert bool(out.loc[spike_ts, "is_anomaly"]) is True


def test_output_columns_present(frame_with_spike: pd.DataFrame) -> None:
    out = detect_anomalies(frame_with_spike)
    for col in ["zscore", "is_anomaly", "anomaly_score", "anomaly_methods", "severity"]:
        assert col in out.columns


def test_anomaly_score_in_unit_range(frame_with_spike: pd.DataFrame) -> None:
    out = detect_anomalies(frame_with_spike)
    assert out["anomaly_score"].between(0.0, 1.0).all()


def test_quiet_series_has_few_anomalies() -> None:
    dates = pd.date_range("2023-01-01", periods=200, freq="D")
    prices = 100 + np.linspace(0, 5, 200)  # smooth trend, no shocks
    frame = pd.DataFrame({"close": prices}, index=dates)
    out = detect_anomalies(frame, AnomalyConfig(window=20, contamination=0.01))
    # A smooth ramp should flag only a tiny fraction of points.
    assert out["is_anomaly"].mean() < 0.10


def test_empty_frame_raises() -> None:
    with pytest.raises(ValueError):
        detect_anomalies(pd.DataFrame({"close": []}))


def test_severity_values_valid(frame_with_spike: pd.DataFrame) -> None:
    out = detect_anomalies(frame_with_spike)
    assert set(out["severity"].unique()).issubset({"none", "low", "medium", "high"})
