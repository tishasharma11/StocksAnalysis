"""Integration tests for the pipeline and the FastAPI surface.

Uses the offline 'sample' source so tests need no network access.
"""
from __future__ import annotations

import os
import tempfile

import pytest

# Route the database and exports to a temp dir before importing app modules.
_TMP = tempfile.mkdtemp(prefix="anomaly_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TMP, 'test.db')}"
os.environ["EXPORT_DIR"] = os.path.join(_TMP, "exports")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402
from database.db import init_db  # noqa: E402
from services.pipeline import PipelineRequest, run_pipeline  # noqa: E402

init_db()
client = TestClient(app)


def test_pipeline_runs_end_to_end() -> None:
    result = run_pipeline(PipelineRequest(symbol="TEST", source="sample", lookback_days=180))
    assert result.rows_analyzed == 180
    assert result.anomalies_found >= 1  # sample source injects shocks
    assert result.run_id is not None
    assert result.export_path and os.path.exists(result.export_path)


def test_pipeline_rejects_bad_input() -> None:
    with pytest.raises(ValueError):
        PipelineRequest(symbol="", source="sample")


def test_health_endpoint() -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "sample" in body["sources"]


def test_analyze_endpoint() -> None:
    resp = client.post(
        "/api/v1/analyze",
        json={"symbol": "DEMO", "source": "sample", "lookback_days": 120},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["symbol"] == "DEMO"
    assert body["rows_analyzed"] == 120
    assert isinstance(body["anomalies"], list)


def test_analyze_validation_error() -> None:
    resp = client.post("/api/v1/analyze", json={"symbol": "", "source": "sample"})
    assert resp.status_code == 422  # pydantic schema rejects empty symbol


def test_runs_listing_after_analyze() -> None:
    client.post("/api/v1/analyze", json={"symbol": "LISTED", "source": "sample"})
    resp = client.get("/api/v1/runs")
    assert resp.status_code == 200
    assert any(r["symbol"] == "LISTED" for r in resp.json())
