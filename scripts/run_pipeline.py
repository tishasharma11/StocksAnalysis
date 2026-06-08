#!/usr/bin/env python
"""Command-line runner for the anomaly-detection pipeline.

Example:
    python -m scripts.run_pipeline --symbol AAPL --source sample --lookback 365
    python -m scripts.run_pipeline --symbol bitcoin --source coingecko
"""
from __future__ import annotations

import argparse
import json
import sys

from backend.app.core.logging_config import configure_logging
from database.db import init_db
from services.pipeline import PipelineRequest, run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the anomaly-detection pipeline.")
    parser.add_argument("--symbol", required=True, help="Ticker or coin id (e.g. AAPL, bitcoin)")
    parser.add_argument(
        "--source",
        default="sample",
        choices=["sample", "yfinance", "coingecko"],
        help="Data source to use",
    )
    parser.add_argument("--lookback", type=int, default=365, help="Lookback in days")
    parser.add_argument("--window", type=int, default=20, help="Rolling window size")
    parser.add_argument("--zthreshold", type=float, default=3.0, help="Z-score threshold")
    parser.add_argument("--no-persist", action="store_true", help="Skip DB persistence")
    parser.add_argument("--no-export", action="store_true", help="Skip CSV export")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging("INFO")
    init_db()

    try:
        request = PipelineRequest(
            symbol=args.symbol,
            source=args.source,
            lookback_days=args.lookback,
            window=args.window,
            zscore_threshold=args.zthreshold,
            persist=not args.no_persist,
            export_csv=not args.no_export,
        )
        result = run_pipeline(request)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "symbol": result.symbol,
                "asset_type": result.asset_type,
                "source": result.source,
                "rows_analyzed": result.rows_analyzed,
                "anomalies_found": result.anomalies_found,
                "run_id": result.run_id,
                "export_path": result.export_path,
                "summary": result.summary,
                "top_anomalies": result.anomalies[:10],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
