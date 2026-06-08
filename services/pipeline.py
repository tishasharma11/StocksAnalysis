"""Pipeline orchestration: the single business-logic entry point.

Coordinates ingestion -> feature engineering -> anomaly detection ->
persistence -> Tableau export. The API layer and the CLI both call this so the
behavior is identical regardless of entry point.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from backend.app.core.config import get_settings
from backend.app.core.logging_config import get_logger
from database.db import session_scope
from database.repository import AnalysisRepository
from services.analysis.anomaly import AnomalyConfig, detect_anomalies
from services.analysis.timeseries import enrich_timeseries, summarize
from services.exporters.tableau_exporter import export_for_tableau
from services.ingestion.factory import get_data_source

logger = get_logger(__name__)


@dataclass
class PipelineRequest:
    """Validated inputs for a pipeline run."""

    symbol: str
    source: str = "sample"
    lookback_days: int = 365
    window: int = 20
    zscore_threshold: float = 3.0
    persist: bool = True
    export_csv: bool = True

    def __post_init__(self) -> None:
        if not self.symbol or not self.symbol.strip():
            raise ValueError("symbol is required")
        if self.lookback_days < 5:
            raise ValueError("lookback_days must be >= 5")
        if self.window < 2:
            raise ValueError("window must be >= 2")
        self.symbol = self.symbol.strip()


@dataclass
class PipelineResult:
    """Structured output of a pipeline run."""

    symbol: str
    asset_type: str
    source: str
    rows_analyzed: int
    anomalies_found: int
    run_id: int | None
    export_path: str | None
    summary: dict[str, float]
    anomalies: list[dict[str, Any]] = field(default_factory=list)


def run_pipeline(request: PipelineRequest) -> PipelineResult:
    """Execute the end-to-end anomaly-detection pipeline."""
    settings = get_settings()
    logger.info("Pipeline start: symbol=%s source=%s", request.symbol, request.source)

    # 1. Ingest
    source = get_data_source(request.source)
    raw = source.fetch(request.symbol, lookback_days=request.lookback_days)

    # 2. Feature engineering
    enriched = enrich_timeseries(raw, window=request.window)

    # 3. Anomaly detection
    cfg = AnomalyConfig(
        window=request.window,
        zscore_threshold=request.zscore_threshold,
        iqr_multiplier=settings.iqr_multiplier,
        contamination=settings.isolation_forest_contamination,
    )
    analyzed = detect_anomalies(enriched, cfg)

    method_label = "ensemble(zscore+iqr+stl+iforest)"

    # 4. Persist
    run_id: int | None = None
    if request.persist:
        with session_scope() as session:
            repo = AnalysisRepository(session)
            run = repo.save_run(
                symbol=request.symbol,
                asset_type=source.asset_type,
                source=source.name,
                method=method_label,
                frame=analyzed,
            )
            run_id = run.id

    # 5. Export for Tableau
    export_path: str | None = None
    if request.export_csv:
        export_path = export_for_tableau(
            analyzed, symbol=request.symbol, asset_type=source.asset_type
        )

    anomalies = _extract_anomalies(analyzed)
    result = PipelineResult(
        symbol=request.symbol,
        asset_type=source.asset_type,
        source=source.name,
        rows_analyzed=len(analyzed),
        anomalies_found=int(analyzed["is_anomaly"].sum()),
        run_id=run_id,
        export_path=export_path,
        summary=summarize(analyzed),
        anomalies=anomalies,
    )
    logger.info(
        "Pipeline done: %d rows, %d anomalies, run_id=%s",
        result.rows_analyzed,
        result.anomalies_found,
        run_id,
    )
    return result


def _extract_anomalies(frame: pd.DataFrame, limit: int = 100) -> list[dict[str, Any]]:
    """Return the flagged anomalies as plain dicts for API serialization."""
    flagged = frame[frame["is_anomaly"]].copy()
    flagged = flagged.sort_values("anomaly_score", ascending=False).head(limit)
    records = []
    for ts, row in flagged.iterrows():
        records.append(
            {
                "ts": ts.isoformat(),
                "close": _f(row.get("close")),
                "daily_return": _f(row.get("daily_return")),
                "zscore": _f(row.get("zscore")),
                "anomaly_score": _f(row.get("anomaly_score")),
                "methods": row.get("anomaly_methods") or "",
                "severity": row.get("severity") or "none",
            }
        )
    return records


def _f(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return round(float(value), 6)
