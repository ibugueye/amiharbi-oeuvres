"""
Orchestrateur du pipeline d'IA de contrôle de gestion.

Exécute les 5 étapes de bout en bout :
  1. Génération / chargement des données
  2. Nettoyage et préparation
  3. Prévision (analyse prédictive)
  4. Détection d'anomalies
  5. Génération des rapports (Excel, Markdown) et du dashboard HTML

Usage :
    python3 main.py                # utilise les données existantes dans data/
    python3 main.py --regenerate   # régénère des données synthétiques d'abord
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from data_prep import load_and_prepare
from forecasting import forecast_all
from anomaly_detection import detect_transaction_anomalies, detect_budget_variance_alerts
from report_generator import build_excel_report, build_markdown_summary
from dashboard_builder import build_dashboard


def main():
    parser = argparse.ArgumentParser(description="Pipeline IA de contrôle de gestion")
    parser.add_argument("--regenerate", action="store_true",
                         help="Régénère des données synthétiques avant de lancer le pipeline")
    args = parser.parse_args()

    if args.regenerate:
        print("== 1/5 Génération des données synthétiques ==")
        import generate_sample_data
        generate_sample_data.main()

    print("== 2/5 Chargement et nettoyage des données ==")
    data = load_and_prepare()
    r = data["cleaning_report"]
    print(f"   {r.rows_before} -> {r.rows_after} lignes "
          f"({r.duplicates_removed} doublons supprimés, "
          f"{sum(r.missing_values_filled.values())} valeurs manquantes comblées)")

    print("== 3/5 Prévision (ARIMA / régression) ==")
    forecasts = forecast_all(data["actuals"])
    for cc, res in forecasts.items():
        print(f"   {cc:25s} [{res.method}] "
              f"prévision totale : {res.forecast['forecast'].sum():,.0f} EUR")

    print("== 4/5 Détection d'anomalies ==")
    txn_anomalies = detect_transaction_anomalies(data["transactions"])
    budget_alerts = detect_budget_variance_alerts(data["budget_vs_actual"])
    print(f"   {int(txn_anomalies['is_anomaly'].sum())} transactions anormales, "
          f"{len(budget_alerts)} alertes budgétaires")

    print("== 5/5 Génération des rapports et du dashboard ==")
    xlsx_path = build_excel_report(data, forecasts, txn_anomalies, budget_alerts)
    md_path = build_markdown_summary(data, forecasts, txn_anomalies, budget_alerts)
    dashboard_path = build_dashboard()

    print("\nTerminé. Fichiers générés :")
    print(f"   - {xlsx_path}")
    print(f"   - {md_path}")
    print(f"   - {dashboard_path}")


if __name__ == "__main__":
    main()
