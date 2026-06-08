"""Centralized application configuration.

All settings are loaded from environment variables (or a .env file) so that
secrets and environment-specific values never live in source control.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed, validated application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "Realtime Stock & Crypto Anomaly Detection"
    environment: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"

    # --- Database ---
    # Defaults to a zero-config local SQLite file. Swap for a Postgres URL in prod,
    # e.g. postgresql+psycopg://user:pass@host:5432/anomaly
    database_url: str = "sqlite:///./data/anomaly.db"

    # --- Data ingestion ---
    # "sample" => deterministic synthetic data (offline, used by tests/CI).
    # "yfinance" => live equities. "coingecko" => live crypto.
    default_source: Literal["sample", "yfinance", "coingecko"] = "sample"
    request_timeout_seconds: int = 15

    # --- Anomaly detection defaults ---
    rolling_window: int = Field(default=20, ge=2, description="Rolling window size in periods")
    zscore_threshold: float = Field(default=3.0, gt=0)
    iqr_multiplier: float = Field(default=1.5, gt=0)
    isolation_forest_contamination: float = Field(default=0.02, gt=0, lt=0.5)

    # --- Export ---
    export_dir: str = "./data/exports"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (instantiated once per process)."""
    return Settings()
