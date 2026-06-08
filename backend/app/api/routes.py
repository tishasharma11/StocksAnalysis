"""API routes (controllers).

Thin HTTP layer: validate input, delegate to the business-logic pipeline /
repository, serialize the result. No analytics logic lives here.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    HealthResponse,
    RunSummary,
)
from backend.app.core.config import get_settings
from backend.app.core.logging_config import get_logger
from database.db import get_session
from database.repository import AnalysisRepository
from services.ingestion.factory import available_sources
from services.pipeline import PipelineRequest, run_pipeline

logger = get_logger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Liveness probe and capability advertisement."""
    settings = get_settings()
    return HealthResponse(
        app=settings.app_name,
        environment=settings.environment,
        sources=available_sources(),
    )


@router.post("/analyze", response_model=AnalyzeResponse, tags=["analysis"])
def analyze(payload: AnalyzeRequest) -> AnalyzeResponse:
    """Run the anomaly-detection pipeline for a symbol."""
    try:
        request = PipelineRequest(
            symbol=payload.symbol,
            source=payload.source,
            lookback_days=payload.lookback_days,
            window=payload.window,
            zscore_threshold=payload.zscore_threshold,
            persist=payload.persist,
            export_csv=payload.export_csv,
        )
        result = run_pipeline(request)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except RuntimeError as exc:
        # Upstream data-source failures (network, missing dep, etc.)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    except Exception as exc:  # pragma: no cover - safety net
        logger.exception("Unexpected pipeline failure")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error: {exc}",
        )

    return AnalyzeResponse(**result.__dict__)


@router.get("/runs", response_model=list[RunSummary], tags=["analysis"])
def list_runs(
    limit: int = 50, session: Session = Depends(get_session)
) -> list[RunSummary]:
    """List recent analysis runs."""
    repo = AnalysisRepository(session)
    return [
        RunSummary(
            id=r.id,
            symbol=r.symbol,
            asset_type=r.asset_type,
            source=r.source,
            method=r.method,
            rows_analyzed=r.rows_analyzed,
            anomalies_found=r.anomalies_found,
            created_at=r.created_at.isoformat(),
        )
        for r in repo.list_runs(limit=limit)
    ]


@router.get("/runs/{run_id}/anomalies", tags=["analysis"])
def run_anomalies(run_id: int, session: Session = Depends(get_session)) -> dict:
    """Return all anomalies for a given run."""
    repo = AnalysisRepository(session)
    run = repo.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    anomalies = repo.get_anomalies(run_id)
    return {
        "run_id": run_id,
        "symbol": run.symbol,
        "count": len(anomalies),
        "anomalies": [
            {
                "ts": a.ts.isoformat(),
                "close": a.close,
                "zscore": a.zscore,
                "anomaly_score": a.anomaly_score,
                "methods": a.anomaly_methods,
                "severity": a.severity,
            }
            for a in anomalies
        ],
    }
