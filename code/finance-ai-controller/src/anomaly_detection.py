"""
Détection d'anomalies dans les transactions financières.

Combine deux approches complémentaires :
  1. Isolation Forest (ML) sur les transactions individuelles, par centre de
     coût, pour repérer les montants statistiquement inhabituels compte tenu
     du vendor et du jour du mois.
  2. Règles métier explicites sur les écarts budgétaires mensuels (utile pour
     les contrôleurs de gestion qui veulent des seuils simples et auditables).
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

CONTAMINATION = 0.03          # % de transactions attendues comme anomalies
BUDGET_VARIANCE_ALERT_PCT = 15  # seuil d'alerte sur l'écart budgétaire mensuel


def detect_transaction_anomalies(transactions: pd.DataFrame) -> pd.DataFrame:
    """Applique un Isolation Forest par centre de coût sur le montant des
    transactions (en excluant les centres avec trop peu de données pour un
    modèle fiable).
    """
    results = []
    for cc, group in transactions.groupby("cost_center"):
        group = group.copy()
        if len(group) < 20:
            group["is_anomaly"] = False
            group["anomaly_score"] = 0.0
            results.append(group)
            continue

        features = group[["amount"]].copy()
        features["day_of_month"] = group["date"].dt.day

        model = IsolationForest(
            contamination=CONTAMINATION, random_state=42, n_estimators=200
        )
        raw_pred = model.fit_predict(features)
        scores = model.decision_function(features)

        group["is_anomaly"] = raw_pred == -1
        group["anomaly_score"] = -scores  # score plus élevé = plus anormal
        results.append(group)

    return pd.concat(results, ignore_index=True).sort_values(
        "anomaly_score", ascending=False
    )


def detect_budget_variance_alerts(budget_vs_actual: pd.DataFrame,
                                   threshold_pct: float = BUDGET_VARIANCE_ALERT_PCT) -> pd.DataFrame:
    """Signale les mois/centres de coût où l'écart au budget dépasse le seuil."""
    alerts = budget_vs_actual[
        budget_vs_actual["variance_pct"].abs() >= threshold_pct
    ].copy()
    alerts["severity"] = np.where(
        alerts["variance_pct"].abs() >= threshold_pct * 2, "Critique", "Attention"
    )
    return alerts.sort_values("variance_pct", key=abs, ascending=False)


def summarize_anomalies(transaction_anomalies: pd.DataFrame, top_n: int = 15) -> pd.DataFrame:
    """Retourne les N transactions les plus anormales, pour affichage dans le rapport."""
    flagged = transaction_anomalies[transaction_anomalies["is_anomaly"]]
    cols = ["transaction_id", "date", "cost_center", "vendor", "amount", "anomaly_score"]
    return flagged[cols].head(top_n).reset_index(drop=True)


if __name__ == "__main__":
    from data_prep import load_and_prepare

    data = load_and_prepare()
    txn_anomalies = detect_transaction_anomalies(data["transactions"])
    budget_alerts = detect_budget_variance_alerts(data["budget_vs_actual"])

    print(f"Transactions anormales détectées : {txn_anomalies['is_anomaly'].sum()} "
          f"/ {len(txn_anomalies)}")
    print(summarize_anomalies(txn_anomalies, top_n=5))
    print(f"\nAlertes d'écart budgétaire (>= {BUDGET_VARIANCE_ALERT_PCT}%) : {len(budget_alerts)}")
    print(budget_alerts[["month", "cost_center", "variance_pct", "severity"]].head(5))
