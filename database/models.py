"""SQLAlchemy ORM models for persisting analyzed price series and anomalies."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class AnalysisRun(Base):
    """A single execution of the pipeline for one symbol over a date range."""

    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    asset_type: Mapped[str] = mapped_column(String(16))  # "stock" | "crypto"
    source: Mapped[str] = mapped_column(String(32))
    method: Mapped[str] = mapped_column(String(64))
    rows_analyzed: Mapped[int] = mapped_column(Integer, default=0)
    anomalies_found: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    observations: Mapped[list["PriceObservation"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class PriceObservation(Base):
    """One time-stamped, analyzed price point with anomaly metadata."""

    __tablename__ = "price_observations"
    __table_args__ = (
        UniqueConstraint("run_id", "ts", name="uq_run_ts"),
        Index("ix_obs_symbol_ts", "symbol", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, index=True)

    close: Mapped[float] = mapped_column(Float)
    daily_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    rolling_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    rolling_std: Mapped[float | None] = mapped_column(Float, nullable=True)
    volatility: Mapped[float | None] = mapped_column(Float, nullable=True)
    zscore: Mapped[float | None] = mapped_column(Float, nullable=True)

    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    anomaly_methods: Mapped[str | None] = mapped_column(String(255), nullable=True)
    severity: Mapped[str | None] = mapped_column(String(16), nullable=True)

    run: Mapped["AnalysisRun"] = relationship(back_populates="observations")
