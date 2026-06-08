// Lightweight control panel: triggers the backend pipeline and previews results.
// The production BI surface is Tableau; this panel is for quick interactive runs.

const API = "/api/v1";
let chart = null;

const $ = (id) => document.getElementById(id);

async function loadHealth() {
  try {
    const res = await fetch(`${API}/health`);
    const data = await res.json();
    $("env-badge").textContent = `${data.environment} · ${data.status}`;
  } catch {
    $("env-badge").textContent = "backend offline";
  }
}

function setStatus(msg, isError = false) {
  const el = $("status");
  el.textContent = msg;
  el.style.color = isError ? "var(--danger)" : "var(--muted)";
}

function renderMetrics(body) {
  const s = body.summary;
  const cards = [
    { label: "Rows", value: body.rows_analyzed },
    { label: "Anomalies", value: body.anomalies_found },
    { label: "Total return", value: `${s.total_return_pct.toFixed(1)}%` },
    { label: "Daily vol", value: `${s.daily_volatility_pct.toFixed(2)}%` },
  ];
  $("metrics").innerHTML = cards
    .map((c) => `<div class="metric"><div class="label">${c.label}</div><div class="value">${c.value}</div></div>`)
    .join("");
}

function renderTable(anomalies) {
  const tbody = $("anomaly-table").querySelector("tbody");
  if (!anomalies.length) {
    tbody.innerHTML = `<tr><td colspan="6">No anomalies detected.</td></tr>`;
    return;
  }
  tbody.innerHTML = anomalies
    .map((a) => {
      const date = a.ts.slice(0, 10);
      const ret = a.daily_return != null ? `${(a.daily_return * 100).toFixed(2)}%` : "—";
      const z = a.zscore != null ? a.zscore.toFixed(2) : "—";
      return `<tr>
        <td>${date}</td>
        <td>${a.close != null ? a.close.toFixed(2) : "—"}</td>
        <td>${ret}</td>
        <td>${z}</td>
        <td>${a.methods}</td>
        <td class="sev-${a.severity}">${a.severity}</td>
      </tr>`;
    })
    .join("");
}

function renderChart(anomalies) {
  // Plot anomaly points by score; full price series lives in Tableau.
  const ctx = $("price-chart").getContext("2d");
  if (chart) chart.destroy();
  const points = anomalies.map((a) => ({ x: a.ts.slice(0, 10), y: a.close }));
  chart = new Chart(ctx, {
    type: "scatter",
    data: {
      datasets: [{
        label: "Anomalous close price",
        data: points,
        backgroundColor: "#ff5d5d",
        pointRadius: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { type: "category", ticks: { color: "#8b98a5" }, grid: { color: "#2c3742" } },
        y: { ticks: { color: "#8b98a5" }, grid: { color: "#2c3742" } },
      },
      plugins: { legend: { labels: { color: "#e6edf3" } } },
    },
  });
}

async function runAnalysis() {
  const btn = $("run-btn");
  btn.disabled = true;
  setStatus("Running pipeline…");

  const payload = {
    symbol: $("symbol").value.trim(),
    source: $("source").value,
    lookback_days: Number($("lookback").value),
    window: Number($("window").value),
    zscore_threshold: Number($("zthreshold").value),
  };

  try {
    const res = await fetch(`${API}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Request failed (${res.status})`);
    }
    const body = await res.json();
    renderMetrics(body);
    renderTable(body.anomalies);
    renderChart(body.anomalies);
    setStatus(`Done · ${body.anomalies_found} anomalies · CSV: ${body.export_path || "n/a"}`);
  } catch (e) {
    setStatus(e.message, true);
  } finally {
    btn.disabled = false;
  }
}

$("run-btn").addEventListener("click", runAnalysis);
loadHealth();
