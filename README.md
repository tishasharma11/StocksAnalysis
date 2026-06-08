# Realtime Stock &amp; Crypto Anomaly Detection

An end-to-end data application that pulls historical stock and cryptocurrency
price data, applies an ensemble of statistical and machine-learning anomaly
detectors to flag unusual price events, persists the results, and feeds a tidy
extract into **Tableau** for an interactive monitoring dashboard.

Built to showcase **time series analysis, Python, statistical methods, and BI
tooling** — the core skill set for a data analyst role.

---

## Why this stack

The prompt's generic fallback (React + Node + Mongo) is the wrong fit for an
analytics project: Node has no serious time-series/statistical ecosystem. This
project instead uses the stack a real data team would reach for:

| Layer | Choice | Justification |
|-------|--------|---------------|
| Analytics | **pandas, numpy, scipy, statsmodels, scikit-learn** | Industry-standard Python data stack; STL decomposition + Isolation Forest live here |
| API / Backend | **FastAPI + Uvicorn** | Async, auto-generated OpenAPI docs, Pydantic validation, Python-native so it shares the analytics code |
| Persistence | **SQLAlchemy** (SQLite default → PostgreSQL-ready) | Zero-config locally, production-grade when needed |
| BI / Visualization | **Tableau** | The deliverable recruiters click; fed by a tidy CSV/DB extract |
| Control panel | **Vanilla JS + Chart.js** | A thin trigger/preview UI — kept deliberately light so the analytics, not frontend plumbing, is the showcase |

---

## Features

- **Multi-source ingestion** — equities (Yahoo Finance), crypto (CoinGecko),
  and a deterministic offline **sample** source so the project runs and tests
  with zero network access.
- **Time series feature engineering** — daily/log returns, rolling mean &amp; std,
  annualized rolling volatility, Bollinger-style bands.
- **Anomaly-detection ensemble** combining four complementary methods:
  1. Rolling **Z-score** (local deviation)
  2. **IQR / Tukey fence** on returns
  3. **STL decomposition** residuals (seasonal-trend, `statsmodels`)
  4. **Isolation Forest** (unsupervised ML, `scikit-learn`)
  Each point gets an agreement-based `anomaly_score`, the firing methods, and a
  `severity` label (none / low / medium / high).
- **Persistence** of every run and observation via SQLAlchemy.
- **Tableau-ready CSV export** plus a full dashboard build guide.
- **REST API** with OpenAPI docs, plus a **CLI** runner and a **web control panel**.
- **17 automated tests** (unit + integration) — all offline.

---

## Architecture

Layered / clean architecture with strict separation of concerns. The API and
CLI are thin entry points; all logic lives in the `services` layer; persistence
is isolated behind a repository.

```
                ┌──────────────────────────────────────────────┐
   Browser ───► │  Frontend (control panel)  +  Tableau (BI)    │
                └───────────────┬──────────────────────────────-┘
                                │ HTTP (JSON)
                ┌───────────────▼──────────────────────────────┐
   API layer    │  FastAPI  ·  routes (controllers) · schemas   │
   (backend/)   │            validation · error handling        │
                └───────────────┬──────────────────────────────┘
                                │ calls
                ┌───────────────▼──────────────────────────────┐
   Business     │  services/pipeline.py  (orchestrator)         │
   logic        │   ├─ ingestion/  (stock · crypto · sample)    │
   (services/)  │   ├─ analysis/   (timeseries · anomaly)       │
                │   └─ exporters/  (tableau_exporter)           │
                └───────────────┬──────────────────────────────┘
                                │ via repository
                ┌───────────────▼──────────────────────────────┐
   Data         │  database/  (models · session · repository)  │
                │  SQLite / PostgreSQL                          │
                └──────────────────────────────────────────────┘
```

### Project structure

```
realtime-stock-anomaly-detection/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app factory + lifespan
│   │   ├── api/
│   │   │   ├── routes.py          # controllers (thin HTTP layer)
│   │   │   └── schemas.py         # Pydantic request/response models
│   │   └── core/
│   │       ├── config.py          # env-driven settings
│   │       └── logging_config.py  # logging setup
│   ├── requirements.txt
│   └── .env.example
├── services/                      # business logic (no HTTP, no ORM)
│   ├── ingestion/                 # base + stock + crypto + sample + factory
│   ├── analysis/                  # timeseries.py + anomaly.py
│   ├── exporters/                 # tableau_exporter.py
│   └── pipeline.py                # end-to-end orchestrator
├── database/                      # models.py · db.py · repository.py
├── frontend/                      # index.html · styles.css · app.js
├── tableau/                       # TABLEAU_GUIDE.md
├── tests/                         # test_timeseries · test_anomaly · test_pipeline_api
├── scripts/run_pipeline.py        # CLI entry point
├── Dockerfile · docker-compose.yml
└── README.md
```

---

## API endpoints

Base path: `/api/v1` · Interactive docs at `/docs` (Swagger) and `/redoc`.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET`  | `/health` | Liveness + available data sources |
| `POST` | `/analyze` | Run the full pipeline for a symbol; returns summary + anomalies |
| `GET`  | `/runs` | List recent analysis runs |
| `GET`  | `/runs/{run_id}/anomalies` | Anomalies for a specific run |

**Example request**

```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"symbol": "AAPL", "source": "sample", "lookback_days": 365, "window": 20}'
```

---

## Setup &amp; run

### Prerequisites
- Python 3.10+

### 1. Install

```bash
git clone <your-repo-url>
cd realtime-stock-anomaly-detection
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
```

### 2. Configure

```bash
cp backend/.env.example .env        # defaults work out of the box (SQLite + sample source)
```

### 3. Run the API + web panel

```bash
uvicorn backend.app.main:app --reload --port 8000
```

- Control panel: <http://localhost:8000/>
- Swagger docs:  <http://localhost:8000/docs>

### 4. Or run the pipeline from the CLI

```bash
# Offline demo (no network needed):
python -m scripts.run_pipeline --symbol AAPL --source sample --lookback 365

# Live equities:
python -m scripts.run_pipeline --symbol MSFT --source yfinance

# Live crypto:
python -m scripts.run_pipeline --symbol bitcoin --source coingecko
```

Each run writes `data/exports/<SYMBOL>_anomalies.csv`.

### 5. Build the Tableau dashboard

Connect Tableau to `data/exports/<SYMBOL>_anomalies.csv` and follow
[`tableau/TABLEAU_GUIDE.md`](tableau/TABLEAU_GUIDE.md). Publish to Tableau Public
and link it from this README and your resume.

### 6. (Optional) PostgreSQL via Docker

```bash
docker compose up --build
```

---

## Testing

```bash
pytest -v          # 17 tests, fully offline (uses the sample data source)
```

Coverage spans time series feature engineering, the anomaly-detection ensemble
(including injected-shock detection), the end-to-end pipeline, and the API.

---

## Database setup

No manual step required: tables are created automatically on startup via
`init_db()`. Switch to PostgreSQL by setting `DATABASE_URL` in `.env` (or use the
provided `docker-compose.yml`). SQLAlchemy handles both with no code changes.

---

## Resume / portfolio framing

> Built an end-to-end **time series anomaly-detection** system in **Python** —
> ingesting stock and crypto data, engineering rolling-volatility features, and
> flagging unusual price events with an **ensemble of statistical (rolling
> z-score, STL decomposition, IQR) and ML (Isolation Forest)** methods — served
> via a **FastAPI** REST API and visualized in an interactive **Tableau**
> dashboard. *(ATS keywords: Python, pandas, NumPy, scikit-learn, statsmodels,
> time series analysis, anomaly detection, statistical analysis, REST API, SQL,
> Tableau, data visualization, ETL.)*

## License

MIT — free to use in your portfolio.
