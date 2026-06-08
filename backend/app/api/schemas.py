"""Pydantic schemas for API request validation and response serialization."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    """Request body for triggering an anomaly-detection run."""

    symbol: str = Field(..., min_length=1, max_length=32, examples=["AAPL", "bitcoin"])
    source: Literal["sample", "yfinance", "coingecko"] = "sample"
    lookback_days: int = Field(default=365, ge=5, le=3650)
    window: int = Field(default=20, ge=2, le=250)
    zscore_threshold: float = Field(default=3.0, gt=0, le=10)
    persist: bool = True
    export_csv: bool = True


class AnomalyPoint(BaseModel):
    ts: str
    close: float | None = None
    daily_return: float | None = None
    zscore: float | None = None
    anomaly_score: float | None = None
    methods: str = ""
    severity: str = "none"


class AnalyzeResponse(BaseModel):
    symbol: str
    asset_type: str
    source: str
    rows_analyzed: int
    anomalies_found: int
    run_id: int | None = None
    export_path: str | None = None
    summary: dict[str, float]
    anomalies: list[AnomalyPoint]


class RunSummary(BaseModel):
    id: int
    symbol: str
    asset_type: str
    source: str
    method: str
    rows_analyzed: int
    anomalies_found: int
    created_at: str


class HealthResponse(BaseModel):
    status: str = "ok"
    app: str
    environment: str
    sources: list[str]
