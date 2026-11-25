"""
Génération automatique de rapports financiers.

Produit deux livrables à partir des résultats des autres modules :
  - output/rapport_controle_gestion.xlsx : classeur multi-onglets pour les
    contrôleurs de gestion (KPIs, budget vs réel, prévisions, anomalies)
  - output/rapport_controle_gestion.md    : résumé exécutif lisible, prêt à
    coller dans un email ou une présentation
"""
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

MOIS_FR = {
    1: "janvier", 2: "février", 3: "mars", 4: "avril", 5: "mai", 6: "juin",
    7: "juillet", 8: "août", 9: "septembre", 10: "octobre", 11: "novembre", 12: "décembre",
}


def _mois_fr(ts: pd.Timestamp) -> str:
    return f"{MOIS_FR[ts.month]} {ts.year}"

HEADER_FILL = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(size=14, bold=True, color="1F2937")


def _write_df_to_sheet(ws, df: pd.DataFrame, start_row: int = 1):
    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), start=start_row):
        for c_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            if r_idx == start_row:
                cell.fill = HEADER_FILL
                cell.font = HEADER_FONT
                cell.alignment = Alignment(horizontal="center")
    for col_idx, col in enumerate(df.columns, start=1):
        max_len = max(df[col].astype(str).map(len).max() if len(df) else 0, len(str(col)))
        ws.column_dimensions[chr(64 + col_idx) if col_idx <= 26 else "A"].width = min(max_len + 4, 40)


def build_excel_report(data: dict, forecasts: dict, txn_anomalies: pd.DataFrame,
                        budget_alerts: pd.DataFrame,
                        path: Path | None = None) -> Path:
    path = path or OUTPUT_DIR / "rapport_controle_gestion.xlsx"
    wb = Workbook()

    # --- Onglet Synthèse ---
    ws = wb.active
    ws.title = "Synthèse"
    ws["A1"] = "Rapport de Contrôle de Gestion — Généré automatiquement"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Date de génération : {datetime.now().strftime('%d/%m/%Y %H:%M')}"

    bva = data["budget_vs_actual"]
    total_budget = bva["budgeted_amount"].sum()
    total_actual = bva["actual_spend"].sum()
    kpi_df = pd.DataFrame({
        "Indicateur": [
            "Budget total (période)", "Dépense réelle totale (période)",
            "Écart total", "Écart total (%)", "Nb transactions analysées",
            "Nb anomalies détectées", "Nb alertes d'écart budgétaire",
        ],
        "Valeur": [
            round(total_budget, 2), round(total_actual, 2),
            round(total_actual - total_budget, 2),
            round((total_actual - total_budget) / total_budget * 100, 2),
            len(data["transactions"]), int(txn_anomalies["is_anomaly"].sum()),
            len(budget_alerts),
        ],
    })
    _write_df_to_sheet(ws, kpi_df, start_row=4)

    # --- Onglet Budget vs Réel ---
    ws2 = wb.create_sheet("Budget vs Réel")
    _write_df_to_sheet(ws2, bva.round(2))

    # --- Onglet Prévisions ---
    ws3 = wb.create_sheet("Prévisions")
    forecast_rows = []
    for cc, res in forecasts.items():
        for _, r in res.forecast.iterrows():
            forecast_rows.append({
                "cost_center": cc, "month": r["month"].strftime("%Y-%m"),
                "methode": res.method, "prevision": round(r["forecast"], 2),
                "borne_basse": round(r["lower_ci"], 2), "borne_haute": round(r["upper_ci"], 2),
            })
    _write_df_to_sheet(ws3, pd.DataFrame(forecast_rows))

    # --- Onglet Anomalies transactions ---
    ws4 = wb.create_sheet("Anomalies Transactions")
    flagged = txn_anomalies[txn_anomalies["is_anomaly"]][
        ["transaction_id", "date", "cost_center", "vendor", "amount", "anomaly_score"]
    ].copy()
    flagged["date"] = flagged["date"].dt.strftime("%Y-%m-%d")
    flagged["anomaly_score"] = flagged["anomaly_score"].round(3)
    _write_df_to_sheet(ws4, flagged)

    # --- Onglet Alertes budgétaires ---
    ws5 = wb.create_sheet("Alertes Budgétaires")
    alerts_out = budget_alerts[
        ["month", "cost_center", "budgeted_amount", "actual_spend", "variance", "variance_pct", "severity"]
    ].copy()
    alerts_out["month"] = alerts_out["month"].dt.strftime("%Y-%m")
    alerts_out = alerts_out.round(2)
    _write_df_to_sheet(ws5, alerts_out)

    wb.save(path)
    return path


def build_markdown_summary(data: dict, forecasts: dict, txn_anomalies: pd.DataFrame,
                            budget_alerts: pd.DataFrame,
                            path: Path | None = None) -> Path:
    path = path or OUTPUT_DIR / "rapport_controle_gestion.md"
    bva = data["budget_vs_actual"]
    total_budget = bva["budgeted_amount"].sum()
    total_actual = bva["actual_spend"].sum()
    ecart_pct = (total_actual - total_budget) / total_budget * 100

    critical_alerts = budget_alerts[budget_alerts["severity"] == "Critique"]

    total_forecast_next = sum(r.forecast["forecast"].sum() for r in forecasts.values())

    lines = [
        "# Rapport de Contrôle de Gestion",
        f"*Généré automatiquement le {datetime.now().strftime('%d/%m/%Y à %H:%M')}*",
        "",
        "## Résumé exécutif",
        "",
        f"Sur la période analysée, le budget total s'élève à **{total_budget:,.0f} EUR** "
        f"pour une dépense réelle de **{total_actual:,.0f} EUR**, soit un écart de "
        f"**{ecart_pct:+.1f}%**. L'analyse porte sur {len(data['transactions']):,} transactions "
        f"réparties sur {bva['cost_center'].nunique()} centres de coût.",
        "",
        f"Le modèle prédictif estime la dépense totale des 3 prochains mois à environ "
        f"**{total_forecast_next:,.0f} EUR**, tous centres de coût confondus.",
        "",
        f"{int(txn_anomalies['is_anomaly'].sum())} transactions ont été signalées comme "
        f"statistiquement anormales, et {len(budget_alerts)} écarts budgétaires dépassent "
        f"le seuil d'alerte ({len(critical_alerts)} classés critiques).",
        "",
        "## Alertes critiques",
        "",
    ]
    if len(critical_alerts):
        for _, r in critical_alerts.head(10).iterrows():
            lines.append(
                f"- **{r['cost_center']}** ({_mois_fr(r['month'])}) : "
                f"écart de {r['variance_pct']:+.1f}% "
                f"(réel {r['actual_spend']:,.0f} EUR vs budget {r['budgeted_amount']:,.0f} EUR)"
            )
    else:
        lines.append("Aucune alerte critique sur la période.")

    lines += ["", "## Prévisions par centre de coût (3 prochains mois)", ""]
    lines.append("| Centre de coût | Méthode | Prévision totale (3 mois) |")
    lines.append("|---|---|---|")
    for cc, res in forecasts.items():
        lines.append(f"| {cc} | {res.method} | {res.forecast['forecast'].sum():,.0f} EUR |")

    lines += ["", "## Détails", "",
              "Le classeur Excel joint (`rapport_controle_gestion.xlsx`) contient le détail "
              "complet : budget vs réel mois par mois, prévisions avec intervalles de confiance, "
              "liste des transactions anormales et des alertes budgétaires.", ""]

    path.write_text("\n".join(lines), encoding="utf-8")
    return path


if __name__ == "__main__":
    from data_prep import load_and_prepare
    from forecasting import forecast_all
    from anomaly_detection import detect_transaction_anomalies, detect_budget_variance_alerts

    data = load_and_prepare()
    forecasts = forecast_all(data["actuals"])
    txn_anomalies = detect_transaction_anomalies(data["transactions"])
    budget_alerts = detect_budget_variance_alerts(data["budget_vs_actual"])

    xlsx_path = build_excel_report(data, forecasts, txn_anomalies, budget_alerts)
    md_path = build_markdown_summary(data, forecasts, txn_anomalies, budget_alerts)
    print(f"[OK] Rapport Excel : {xlsx_path}")
    print(f"[OK] Résumé Markdown : {md_path}")
