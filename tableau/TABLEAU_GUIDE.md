# Tableau Dashboard Build Guide

The pipeline writes a tidy, denormalized extract to
`data/exports/<SYMBOL>_anomalies.csv`. Tableau connects directly to that file
(or to the SQLite/Postgres database). This guide walks through building the
"Price & Anomaly Monitor" dashboard that completes the BI layer of the project.

## 1. Connect to the data

1. Open **Tableau Public** (free) or **Tableau Desktop**.
2. **Connect → Text file →** select `data/exports/AAPL_anomalies.csv`.
   (To combine multiple symbols, point Tableau at the `exports/` folder using a
   wildcard union so new symbols appear automatically.)
3. Confirm field types: `ts` = Date/Datetime, `is_anomaly` = Boolean,
   `severity` = String, all numeric measures = Number (decimal).

## Extract schema

| Field | Type | Meaning |
|-------|------|---------|
| `ts` | datetime | Observation timestamp |
| `symbol` / `asset_type` | string | Identifier and stock/crypto flag |
| `close` | float | Closing price |
| `daily_return` | float | Day-over-day percentage change |
| `rolling_mean` / `rolling_std` | float | Local moving statistics |
| `upper_band` / `lower_band` | float | Bollinger-style ±2σ bounds |
| `volatility` | float | Annualized rolling volatility |
| `zscore` | float | Rolling z-score |
| `is_anomaly` | boolean | Ensemble verdict |
| `anomaly_score` | float (0–1) | Fraction of detectors agreeing |
| `anomaly_methods` | string | Which detectors fired |
| `severity` | string | none / low / medium / high |

## 2. Sheet 1 — Price line with anomaly markers

- Columns: `ts` (continuous, exact date).
- Rows: `close`.
- Add `upper_band` and `lower_band` as additional Rows, then right-click →
  **Dual Axis** and synchronize, to draw the volatility envelope.
- Drag `is_anomaly` to **Color**; drag `severity` to **Shape** or **Size** so
  high-severity events stand out as large red dots.
- Add `zscore`, `anomaly_methods`, and `daily_return` to **Tooltip**.

## 3. Sheet 2 — Anomaly severity breakdown

- A bar chart: `severity` on Columns, `COUNT(is_anomaly)` on Rows (filter
  `is_anomaly = True`). Color by `severity` (red / orange / green).

## 4. Sheet 3 — Returns distribution (statistical context)

- Histogram of `daily_return` (create bins of ~0.5%). Overlay anomalous returns
  in red to show they sit in the distribution tails — this visually justifies
  the statistical method to non-technical viewers.

## 5. Sheet 4 — Anomaly detail table

- Text table: `ts`, `close`, `daily_return`, `zscore`, `anomaly_methods`,
  `severity`, filtered to `is_anomaly = True`, sorted by `anomaly_score` desc.

## 6. Assemble the dashboard

1. New **Dashboard**, set size to Automatic.
2. Place Sheet 1 large across the top, Sheets 2 & 3 side-by-side in the middle,
   Sheet 4 along the bottom.
3. Add a **Symbol** filter and a **Date Range** filter; apply them to all sheets
   ("Apply to Worksheets → All Using This Data Source").
4. Add a `severity` highlight action so clicking a bar in Sheet 2 highlights the
   matching points in Sheet 1.
5. Title it **"Price & Anomaly Monitor — <Symbol>"**.

## 7. Publish for your portfolio

- **Tableau Public:** Server → Publish to Tableau Public. The shareable link is
  exactly what recruiters click after the resume passes ATS screening.
- Add the published link to your README and resume, e.g.:
  *"Built an anomaly-detection dashboard in Tableau on a Python/FastAPI pipeline
  using rolling z-score, STL decomposition, and Isolation Forest — published at
  &lt;link&gt;."*

> Tip: For a live refresh, schedule the CLI (`scripts/run_pipeline.py`) via cron
> to regenerate the CSV, and use Tableau's extract refresh or a published data
> source so the dashboard stays current.
