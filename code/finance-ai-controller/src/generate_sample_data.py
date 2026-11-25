"""
Génère des données financières synthétiques réalistes pour tester le pipeline.
Remplacez cette étape par une connexion à vos vraies sources (ERP, comptabilité,
data warehouse) en production.

Produit deux fichiers dans data/ :
  - transactions.csv   : transactions individuelles (niveau le plus fin)
  - budgets.csv         : budget mensuel alloué par centre de coût
"""
import numpy as np
import pandas as pd
from pathlib import Path

RNG = np.random.default_rng(42)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

COST_CENTERS = [
    "Marketing", "IT & Infrastructure", "Ressources Humaines",
    "Ventes", "R&D", "Logistique", "Administration",
]

# Dépense mensuelle "de base" par centre de coût (échelle réaliste, en euros)
BASE_SPEND = {
    "Marketing": 45000,
    "IT & Infrastructure": 60000,
    "Ressources Humaines": 30000,
    "Ventes": 55000,
    "R&D": 70000,
    "Logistique": 40000,
    "Administration": 20000,
}

N_MONTHS = 30  # ~2.5 ans d'historique mensuel


def generate_budgets() -> pd.DataFrame:
    months = pd.date_range(end=pd.Timestamp.today().normalize().replace(day=1),
                            periods=N_MONTHS, freq="MS")
    rows = []
    for cc in COST_CENTERS:
        base = BASE_SPEND[cc]
        # légère croissance annuelle du budget + saisonnalité douce
        for i, month in enumerate(months):
            trend = 1 + 0.015 * (i / 12)
            budget = base * trend
            rows.append({"month": month, "cost_center": cc,
                         "budgeted_amount": round(budget, 2)})
    return pd.DataFrame(rows)


def generate_transactions(budgets: pd.DataFrame) -> pd.DataFrame:
    rows = []
    txn_id = 100000
    for cc in COST_CENTERS:
        cc_budgets = budgets[budgets.cost_center == cc].reset_index(drop=True)
        for i, row in cc_budgets.iterrows():
            month = row.month
            budget = row.budgeted_amount

            # bruit normal autour du budget +  tendance saisonnière (fin d'année plus dépensière)
            seasonality = 1 + 0.12 * np.sin((month.month / 12) * 2 * np.pi + 1)
            noise = RNG.normal(1.0, 0.06)
            actual_month_total = budget * seasonality * noise

            # découper le total mensuel en transactions individuelles (5 à 15 par mois)
            n_txns = RNG.integers(5, 16)
            weights = RNG.dirichlet(np.ones(n_txns))
            amounts = actual_month_total * weights

            # injecter quelques vraies anomalies (dépenses inhabituelles)
            is_anomaly_month = RNG.random() < 0.08
            if is_anomaly_month:
                spike_idx = RNG.integers(0, n_txns)
                amounts[spike_idx] *= RNG.uniform(3.5, 6.0)

            for amt in amounts:
                txn_id += 1
                day = RNG.integers(1, 28)
                rows.append({
                    "transaction_id": f"TXN-{txn_id}",
                    "date": month + pd.Timedelta(days=int(day)),
                    "cost_center": cc,
                    "amount": round(float(amt), 2),
                    "vendor": RNG.choice(
                        ["Fournisseur A", "Fournisseur B", "Fournisseur C",
                         "Fournisseur D", "Interne", "Fournisseur E"]),
                })

    df = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)

    # introduire volontairement quelques problèmes de qualité de données
    # (doublons + valeurs manquantes) pour exercer le module de nettoyage
    dup_sample = df.sample(frac=0.01, random_state=1)
    df = pd.concat([df, dup_sample], ignore_index=True)
    missing_idx = df.sample(frac=0.005, random_state=2).index
    df.loc[missing_idx, "vendor"] = np.nan

    return df


def main():
    budgets = generate_budgets()
    transactions = generate_transactions(budgets)

    budgets.to_csv(DATA_DIR / "budgets.csv", index=False)
    transactions.to_csv(DATA_DIR / "transactions.csv", index=False)

    print(f"[OK] {len(budgets)} lignes de budget -> data/budgets.csv")
    print(f"[OK] {len(transactions)} transactions -> data/transactions.csv")


if __name__ == "__main__":
    main()
