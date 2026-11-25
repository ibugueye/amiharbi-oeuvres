"""
Construit le tableau de bord HTML interactif et autonome (aucune dépendance
réseau : Plotly.js est intégré directement dans le fichier).

Respecte les règles du skill "dataviz" :
  - une forme adaptée au job de chaque graphique (tendance -> ligne,
    comparaison -> barres, magnitude ordonnée -> barres horizontales,
    état -> couleur de statut réservée)
  - palette catégorielle validée (ordre fixe, jamais recyclée par rang)
  - marques fines, légendes toujours présentes, labels directs sélectifs
  - support clair/sombre avec tokens de couleur dédiés
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.offline as pyo

from data_prep import load_and_prepare
from forecasting import forecast_all, FORECAST_HORIZON_MONTHS
from anomaly_detection import (
    detect_transaction_anomalies,
    detect_budget_variance_alerts,
    summarize_anomalies,
)
from generate_sample_data import COST_CENTERS

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# --- Palette (référence du skill dataviz, ordre catégoriel fixe) -----------
CATEGORICAL = {
    "light": ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"],
    "dark":  ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"],
}
STATUS = {
    "light": {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"},
    "dark":  {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"},
}
CHROME = {
    "light": {"surface": "#fcfcfb", "primary": "#0b0b0b", "secondary": "#52514e",
              "muted": "#898781", "grid": "#e1e0d9", "axis": "#c3c2b7"},
    "dark":  {"surface": "#1a1a19", "primary": "#ffffff", "secondary": "#c3c2b7",
              "muted": "#898781", "grid": "#2c2c2a", "axis": "#383835"},
}

FONT = "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif"
FONT_MONO = "'IBM Plex Mono', ui-monospace, 'SF Mono', monospace"


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _base_layout(theme: str, title: str, height: int = 380) -> dict:
    c = CHROME[theme]
    return dict(
        title=dict(text=title, font=dict(size=15, family=FONT, color=c["primary"]), x=0, xanchor="left"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=c["secondary"], size=12),
        margin=dict(l=60, r=30, t=50, b=70),
        height=height,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                     font=dict(color=c["secondary"])),
        xaxis=dict(showgrid=False, showline=True, linecolor=c["axis"], zeroline=False,
                    color=c["muted"]),
        yaxis=dict(showgrid=True, gridcolor=c["grid"], gridwidth=1, zeroline=False,
                    color=c["muted"]),
        hoverlabel=dict(bgcolor=c["surface"], font=dict(family=FONT, color=c["primary"]),
                          bordercolor=c["axis"]),
    )


def build_trend_figure(actuals: pd.DataFrame, forecasts: dict, theme: str) -> go.Figure:
    monthly = actuals.groupby("month", as_index=False)["actual_spend"].sum()
    budgets_monthly = None  # calculé via budget_vs_actual dans main flow, réinjecté ci-dessous

    # agrégat des prévisions (somme tous centres) par mois futur
    fc_frames = [r.forecast.assign(cost_center=cc) for cc, r in forecasts.items()]
    fc_all = pd.concat(fc_frames, ignore_index=True)
    fc_monthly = fc_all.groupby("month", as_index=False)[["forecast", "lower_ci", "upper_ci"]].sum()

    col = CATEGORICAL[theme]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=monthly["month"], y=monthly["actual_spend"], mode="lines+markers",
        name="Dépense réelle", line=dict(color=col[0], width=2, shape="spline"),
        marker=dict(size=6),
        hovertemplate="%{x|%b %Y}<br>Réel : %{y:,.0f} €<extra></extra>",
    ))
    # bande de confiance de la prévision
    fig.add_trace(go.Scatter(
        x=list(fc_monthly["month"]) + list(fc_monthly["month"][::-1]),
        y=list(fc_monthly["upper_ci"]) + list(fc_monthly["lower_ci"][::-1]),
        fill="toself", fillcolor=_hex_to_rgba(col[1], 0.15), line=dict(color="rgba(0,0,0,0)"),
        hoverinfo="skip", showlegend=False, name="Intervalle de confiance",
    ))
    fig.add_trace(go.Scatter(
        x=fc_monthly["month"], y=fc_monthly["forecast"], mode="lines+markers",
        name="Prévision (ARIMA)", line=dict(color=col[1], width=2, dash="dot"),
        marker=dict(size=6, symbol="diamond"),
        hovertemplate="%{x|%b %Y}<br>Prévision : %{y:,.0f} €<extra></extra>",
    ))

    layout = _base_layout(theme, "Dépense réelle mensuelle et prévision à 3 mois (tous centres)")
    layout["yaxis"]["tickformat"] = ",.0f"
    layout["yaxis"]["title"] = "EUR"
    fig.update_layout(**layout)
    return fig


def build_budget_vs_actual_bar(budget_vs_actual: pd.DataFrame, theme: str) -> go.Figure:
    agg = (budget_vs_actual.groupby("cost_center", as_index=False)[["budgeted_amount", "actual_spend"]]
           .sum())
    agg["cost_center"] = pd.Categorical(agg["cost_center"], categories=COST_CENTERS, ordered=True)
    agg = agg.sort_values("cost_center")

    col = CATEGORICAL[theme]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=agg["cost_center"], y=agg["budgeted_amount"], name="Budget",
        marker=dict(color=col[0]),
        hovertemplate="%{x}<br>Budget : %{y:,.0f} €<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=agg["cost_center"], y=agg["actual_spend"], name="Réel",
        marker=dict(color=col[1]),
        hovertemplate="%{x}<br>Réel : %{y:,.0f} €<extra></extra>",
    ))
    layout = _base_layout(theme, "Budget vs réel par centre de coût (période complète)")
    layout["barmode"] = "group"
    layout["bargap"] = 0.25
    layout["bargroupgap"] = 0.08
    layout["yaxis"]["tickformat"] = ",.0f"
    layout["xaxis"]["tickangle"] = -25
    layout["xaxis"]["automargin"] = True
    layout["margin"]["b"] = 100
    fig.update_layout(**layout)
    return fig


def build_forecast_bar(forecasts: dict, theme: str) -> go.Figure:
    rows = [{"cost_center": cc, "total": r.forecast["forecast"].sum()} for cc, r in forecasts.items()]
    df = pd.DataFrame(rows).sort_values("total")
    col = CATEGORICAL[theme]
    fig = go.Figure(go.Bar(
        x=df["total"], y=df["cost_center"], orientation="h",
        marker=dict(color=col[0]),
        text=[f"{v:,.0f} €" for v in df["total"]], textposition="outside",
        textfont=dict(color=CHROME[theme]["secondary"]),
        cliponaxis=False,
        hovertemplate="%{y}<br>Prévision 3 mois : %{x:,.0f} €<extra></extra>",
    ))
    layout = _base_layout(theme, f"Prévision de dépense à {FORECAST_HORIZON_MONTHS} mois par centre de coût", height=340)
    layout["xaxis"]["tickformat"] = ",.0f"
    layout["showlegend"] = False
    layout["yaxis"]["showgrid"] = False
    layout["yaxis"]["automargin"] = True
    layout["xaxis"]["showgrid"] = True
    layout["xaxis"]["gridcolor"] = CHROME[theme]["grid"]
    layout["margin"]["r"] = 90
    layout["margin"]["l"] = 140
    layout["xaxis"]["range"] = [0, df["total"].max() * 1.22]
    fig.update_layout(**layout)
    return fig


def build_anomaly_scatter(txn_anomalies: pd.DataFrame, theme: str) -> go.Figure:
    normal = txn_anomalies[~txn_anomalies["is_anomaly"]]
    anomalous = txn_anomalies[txn_anomalies["is_anomaly"]]
    status = STATUS[theme]
    muted = CHROME[theme]["muted"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=normal["date"], y=normal["amount"], mode="markers", name="Transaction normale",
        marker=dict(size=5, color=muted, opacity=0.55),
        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]}<br>Montant : %{y:,.0f} €<extra></extra>",
        customdata=normal[["cost_center"]].values,
    ))
    fig.add_trace(go.Scatter(
        x=anomalous["date"], y=anomalous["amount"], mode="markers", name="Anomalie détectée",
        marker=dict(size=10, color=status["critical"], line=dict(width=1, color=CHROME[theme]["surface"])),
        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]} — %{customdata[1]}<br>Montant : %{y:,.0f} €<extra></extra>",
        customdata=anomalous[["cost_center", "vendor"]].values,
    ))
    layout = _base_layout(theme, "Détection d'anomalies (Isolation Forest) sur les transactions", height=380)
    layout["yaxis"]["tickformat"] = ",.0f"
    layout["yaxis"]["title"] = "Montant (EUR)"
    fig.update_layout(**layout)
    return fig


def _fig_pair_to_js(fig_light: go.Figure, fig_dark: go.Figure, div_id: str) -> str:
    # fig.to_json() (via Plotly's own encoder) correctly serializes numpy/pandas
    # datetime and array types as JSON — fig.to_dict() + json.dumps does NOT and
    # silently corrupts axes, so to_json() must be used here.
    return (
        f'chartData["{div_id}"] = {{'
        f'light: {fig_light.to_json()}, '
        f'dark: {fig_dark.to_json()}'
        f'}};'
    )


def _severity_badge(sev: str) -> str:
    cls = "badge-critical" if sev == "Critique" else "badge-warning"
    return f'<span class="badge {cls}">{sev}</span>'


def build_tables_html(txn_anomalies: pd.DataFrame, budget_alerts: pd.DataFrame) -> tuple[str, str]:
    top_anomalies = summarize_anomalies(txn_anomalies, top_n=12)
    rows = []
    for _, r in top_anomalies.iterrows():
        rows.append(
            f"<tr><td>{r['transaction_id']}</td><td>{r['date'].strftime('%d/%m/%Y')}</td>"
            f"<td>{r['cost_center']}</td><td>{r['vendor']}</td>"
            f"<td class='num'>{r['amount']:,.0f} €</td><td class='num'>{r['anomaly_score']:.3f}</td></tr>"
        )
    anomalies_table = f"""
    <table class="data-table">
      <thead><tr><th>Transaction</th><th>Date</th><th>Centre de coût</th><th>Fournisseur</th>
      <th class="num">Montant</th><th class="num">Score</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>"""

    alerts_sorted = budget_alerts.sort_values("variance_pct", key=abs, ascending=False).head(12)
    rows2 = []
    for _, r in alerts_sorted.iterrows():
        rows2.append(
            f"<tr><td>{r['month'].strftime('%m/%Y')}</td><td>{r['cost_center']}</td>"
            f"<td class='num'>{r['budgeted_amount']:,.0f} €</td><td class='num'>{r['actual_spend']:,.0f} €</td>"
            f"<td class='num'>{r['variance_pct']:+.1f}%</td><td>{_severity_badge(r['severity'])}</td></tr>"
        )
    alerts_table = f"""
    <table class="data-table">
      <thead><tr><th>Mois</th><th>Centre de coût</th><th class="num">Budget</th>
      <th class="num">Réel</th><th class="num">Écart</th><th>Sévérité</th></tr></thead>
      <tbody>{''.join(rows2)}</tbody>
    </table>"""

    return anomalies_table, alerts_table


def build_dashboard(path: Path | None = None) -> Path:
    path = path or OUTPUT_DIR / "dashboard.html"

    data = load_and_prepare()
    forecasts = forecast_all(data["actuals"])
    txn_anomalies = detect_transaction_anomalies(data["transactions"])
    budget_alerts = detect_budget_variance_alerts(data["budget_vs_actual"])
    bva = data["budget_vs_actual"]

    total_budget = bva["budgeted_amount"].sum()
    total_actual = bva["actual_spend"].sum()
    ecart_pct = (total_actual - total_budget) / total_budget * 100
    n_anomalies = int(txn_anomalies["is_anomaly"].sum())
    n_critical = int((budget_alerts["severity"] == "Critique").sum())

    charts_js = []
    for div_id, builder in [
        ("chart-trend", lambda th: build_trend_figure(data["actuals"], forecasts, th)),
        ("chart-budget-bar", lambda th: build_budget_vs_actual_bar(bva, th)),
        ("chart-forecast-bar", lambda th: build_forecast_bar(forecasts, th)),
        ("chart-anomaly-scatter", lambda th: build_anomaly_scatter(txn_anomalies, th)),
    ]:
        charts_js.append(_fig_pair_to_js(builder("light"), builder("dark"), div_id))

    anomalies_table, alerts_table = build_tables_html(txn_anomalies, budget_alerts)
    plotly_js = pyo.get_plotlyjs()

    html = HTML_TEMPLATE.format(
        plotly_js=plotly_js,
        charts_js="\n".join(charts_js),
        total_budget=f"{total_budget:,.0f}",
        total_actual=f"{total_actual:,.0f}",
        ecart_pct=f"{ecart_pct:+.1f}",
        ecart_class="kpi-negative" if ecart_pct > 0 else "kpi-positive",
        n_transactions=f"{len(data['transactions']):,}",
        n_anomalies=n_anomalies,
        n_alerts=len(budget_alerts),
        n_critical=n_critical,
        anomalies_table=anomalies_table,
        alerts_table=alerts_table,
        generated_at=pd.Timestamp.now().strftime("%d/%m/%Y à %H:%M"),
    )

    path.write_text(html, encoding="utf-8")
    return path


HTML_TEMPLATE = """<title>Pilotage budgétaire</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {{
    color-scheme: light;
    --surface: #fcfcfb;
    --page: #f7f6f3;
    --card: #ffffff;
    --primary: #14140f;
    --secondary: #55534a;
    --muted: #8c897d;
    --grid: #e4e2d9;
    --border: rgba(20,20,15,0.09);
    --good: #0ca30c;
    --warning: #fab219;
    --critical: #d03b3b;
    --accent: #2a78d6;
  }}
  @media (prefers-color-scheme: dark) {{
    :root:where(:not([data-theme="light"])) {{
      color-scheme: dark;
      --surface: #1a1a19; --page: #101110; --card: #1c1d1a;
      --primary: #f5f4ee; --secondary: #c3c2b7; --muted: #8c897d;
      --grid: #2c2c2a; --border: rgba(255,255,255,0.10); --accent: #3987e5;
    }}
  }}
  :root[data-theme="dark"] {{
    color-scheme: dark;
    --surface: #1a1a19; --page: #101110; --card: #1c1d1a;
    --primary: #f5f4ee; --secondary: #c3c2b7; --muted: #8c897d;
    --grid: #2c2c2a; --border: rgba(255,255,255,0.10); --accent: #3987e5;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--page); color: var(--primary);
    font-family: 'IBM Plex Sans', system-ui, -apple-system, "Segoe UI", sans-serif;
    padding: 36px 44px 64px;
  }}
  header {{ margin-bottom: 30px; display: flex; align-items: baseline; justify-content: space-between; gap: 16px; flex-wrap: wrap; }}
  .eyebrow {{
    font-family: 'IBM Plex Mono', ui-monospace, monospace; font-size: 11px; letter-spacing: 0.08em;
    text-transform: uppercase; color: var(--accent); margin: 0 0 6px;
  }}
  h1 {{ font-size: 24px; font-weight: 700; margin: 0 0 4px; text-wrap: balance; letter-spacing: -0.01em; }}
  .subtitle {{ color: var(--secondary); font-size: 13.5px; margin: 0; }}
  .kpi-row {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 28px; }}
  .kpi-card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 16px 18px;
  }}
  .kpi-label {{ font-size: 11.5px; color: var(--secondary); margin-bottom: 8px; letter-spacing: 0.01em; }}
  .kpi-value {{
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 21px; font-weight: 600; font-variant-numeric: tabular-nums;
  }}
  .kpi-positive {{ color: var(--critical); }}
  .kpi-negative {{ color: var(--critical); }}
  .kpi-neutral {{ color: var(--primary); }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 10px;
    padding: 8px 12px 4px; margin-bottom: 20px;
  }}
  .row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  @media (max-width: 900px) {{
    .row {{ grid-template-columns: 1fr; }}
    .kpi-row {{ grid-template-columns: repeat(2, 1fr); }}
  }}
  table.data-table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  table.data-table th {{
    text-align: left; color: var(--secondary); font-weight: 600; font-size: 10.5px;
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    text-transform: uppercase; letter-spacing: 0.05em;
    border-bottom: 1px solid var(--grid); padding: 8px 10px;
  }}
  table.data-table td {{ padding: 8px 10px; border-bottom: 1px solid var(--grid); }}
  table.data-table td.num, table.data-table th.num {{
    text-align: right; font-variant-numeric: tabular-nums; font-family: 'IBM Plex Mono', ui-monospace, monospace;
  }}
  table.data-table tbody tr:hover {{ background: var(--page); }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }}
  .badge-critical {{ background: rgba(208,59,59,0.15); color: var(--critical); }}
  .badge-warning {{ background: rgba(250,178,25,0.20); color: #9a6a00; }}
  .section-title {{ font-size: 14.5px; font-weight: 600; margin: 4px 0 12px; letter-spacing: -0.005em; }}
  footer {{ color: var(--muted); font-size: 12px; margin-top: 24px; font-family: 'IBM Plex Mono', ui-monospace, monospace; }}
  ::selection {{ background: var(--accent); color: #fff; }}
  a {{ color: var(--accent); }}
</style>

<header>
  <div>
    <p class="eyebrow">Contrôle de gestion · IA prédictive</p>
    <h1>Pilotage budgétaire</h1>
    <p class="subtitle">Données synthétiques de démonstration · généré le {generated_at} · à remplacer par une connexion à vos sources réelles</p>
  </div>
</header>

<div class="kpi-row">
  <div class="kpi-card"><div class="kpi-label">Budget total (période)</div><div class="kpi-value kpi-neutral">{total_budget} €</div></div>
  <div class="kpi-card"><div class="kpi-label">Dépense réelle totale</div><div class="kpi-value kpi-neutral">{total_actual} €</div></div>
  <div class="kpi-card"><div class="kpi-label">Écart budgétaire</div><div class="kpi-value {ecart_class}">{ecart_pct}%</div></div>
  <div class="kpi-card"><div class="kpi-label">Transactions analysées</div><div class="kpi-value kpi-neutral">{n_transactions}</div></div>
  <div class="kpi-card"><div class="kpi-label">Anomalies / Alertes</div><div class="kpi-value kpi-neutral">{n_anomalies} / {n_alerts}</div></div>
</div>

<div class="card"><div id="chart-trend"></div></div>

<div class="row">
  <div class="card"><div id="chart-budget-bar"></div></div>
  <div class="card"><div id="chart-forecast-bar"></div></div>
</div>

<div class="card"><div id="chart-anomaly-scatter"></div></div>

<div class="row">
  <div class="card">
    <div class="section-title">Transactions les plus anormales</div>
    {anomalies_table}
  </div>
  <div class="card">
    <div class="section-title">Alertes d'écart budgétaire</div>
    {alerts_table}
  </div>
</div>

<footer>Prototype généré automatiquement — moteur de prévision ARIMA (statsmodels) + détection d'anomalies Isolation Forest (scikit-learn). Remplacez data/*.csv par un export réel pour une analyse en production.</footer>

<script>{plotly_js}</script>
<script>
  var chartData = {{}};
  {charts_js}

  function currentTheme() {{
    var stamped = document.documentElement.getAttribute('data-theme');
    if (stamped === 'dark' || stamped === 'light') return stamped;
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }}

  function renderAll() {{
    var theme = currentTheme();
    Object.keys(chartData).forEach(function(id) {{
      var spec = chartData[id][theme];
      Plotly.newPlot(id, spec.data, spec.layout, {{responsive: true, displayModeBar: false}});
    }});
  }}

  renderAll();
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', renderAll);
</script>
"""


if __name__ == "__main__":
    out = build_dashboard()
    print(f"[OK] Dashboard généré : {out}")
