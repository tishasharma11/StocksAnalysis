"""Repository layer: the only place that touches the ORM directly.

Keeps persistence concerns out of the business-logic services.
"""
from __future__ import annotations

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.logging_config import get_logger
from database.models import AnalysisRun, PriceObservation

logger = get_logger(__name__)


class AnalysisRepository:
    """Persistence operations for analysis runs and observations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def save_run(
        self,
        *,
        symbol: str,
        asset_type: str,
        source: str,
        method: str,
        frame: pd.DataFrame,
    ) -> AnalysisRun:
        """Persist a run and all its analyzed observations.

        ``frame`` must be indexed by timestamp and contain the columns produced
        by the analysis layer.
        """
        anomalies = int(frame["is_anomaly"].sum())
        run = AnalysisRun(
            symbol=symbol,
            asset_type=asset_type,
            source=source,
            method=method,
            rows_analyzed=len(frame),
            anomalies_found=anomalies,
        )
        self._session.add(run)
        self._session.flush()  # populate run.id

        observations = [
            PriceObservation(
                run_id=run.id,
                symbol=symbol,
                ts=ts.to_pydatetime(),
                close=_safe_float(row.get("close")),
                daily_return=_safe_float(row.get("daily_return")),
                rolling_mean=_safe_float(row.get("rolling_mean")),
                rolling_std=_safe_float(row.get("rolling_std")),
                volatility=_safe_float(row.get("volatility")),
                zscore=_safe_float(row.get("zscore")),
                is_anomaly=bool(row.get("is_anomaly", False)),
                anomaly_score=_safe_float(row.get("anomaly_score")),
                anomaly_methods=row.get("anomaly_methods") or None,
                severity=row.get("severity") or None,
            )
            for ts, row in frame.iterrows()
        ]
        self._session.add_all(observations)
        self._session.flush()
        logger.info(
            "Persisted run %s for %s (%d rows, %d anomalies)",
            run.id,
            symbol,
            len(observations),
            anomalies,
        )
        return run

    def get_run(self, run_id: int) -> AnalysisRun | None:
        return self._session.get(AnalysisRun, run_id)

    def list_runs(self, limit: int = 50) -> list[AnalysisRun]:
        stmt = select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(limit)
        return list(self._session.scalars(stmt))

    def get_anomalies(self, run_id: int) -> list[PriceObservation]:
        stmt = (
            select(PriceObservation)
            .where(PriceObservation.run_id == run_id)
            .where(PriceObservation.is_anomaly.is_(True))
            .order_by(PriceObservation.ts)
        )
        return list(self._session.scalars(stmt))


def _safe_float(value: object) -> float | None:
    """Convert NaN / None to None, everything else to float."""
    if value is None:
        return None
    try:
        f = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if pd.isna(f) else f
