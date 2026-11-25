"""
Chargement et nettoyage des données financières.

Ce module centralise toute la logique de "data quality" : c'est le seul
endroit où les fichiers sources sont lus et validés avant d'être utilisés
par les modules de prévision, de détection d'anomalies et de reporting.
"""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@dataclass
class CleaningReport:
    duplicates_removed: int
    missing_values_filled: dict
    rows_before: int
    rows_after: int


def load_transactions(path: Path | None = None) -> pd.DataFrame:
    path = path or DATA_DIR / "transactions.csv"
    df = pd.read_csv(path, parse_dates=["date"])
    return df


def load_budgets(path: Path | None = None) -> pd.DataFrame:
    path = path or DATA_DIR / "budgets.csv"
    df = pd.read_csv(path, parse_dates=["month"])
    return df


def clean_transactions(df: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
    """Nettoie un DataFrame de transactions brutes.

    Étapes :
      1. Suppression des doublons stricts (même transaction_id)
      2. Traitement des valeurs manquantes (vendor -> "Inconnu")
      3. Suppression des montants négatifs ou nuls aberrants
      4. Typage / normalisation des colonnes
    """
    rows_before = len(df)

    # 1. doublons (garder la première occurrence d'un transaction_id)
    n_dup = df.duplicated(subset="transaction_id").sum()
    df = df.drop_duplicates(subset="transaction_id").copy()

    # 2. valeurs manquantes
    missing_filled = {}
    if df["vendor"].isna().any():
        n_missing_vendor = int(df["vendor"].isna().sum())
        df["vendor"] = df["vendor"].fillna("Inconnu")
        missing_filled["vendor"] = n_missing_vendor

    # 3. montants invalides
    invalid_amounts = df["amount"] <= 0
    df = df.loc[~invalid_amounts].copy()

    # 4. normalisation
    df["cost_center"] = df["cost_center"].str.strip()
    df["vendor"] = df["vendor"].str.strip()
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()

    df = df.reset_index(drop=True)

    report = CleaningReport(
        duplicates_removed=int(n_dup),
        missing_values_filled=missing_filled,
        rows_before=rows_before,
        rows_after=len(df),
    )
    return df, report


def monthly_actuals(transactions: pd.DataFrame) -> pd.DataFrame:
    """Agrège les transactions nettoyées en dépense réelle mensuelle par centre de coût."""
    agg = (
        transactions.groupby(["month", "cost_center"], as_index=False)["amount"]
        .sum()
        .rename(columns={"amount": "actual_spend"})
    )
    return agg


def merge_actuals_and_budget(actuals: pd.DataFrame, budgets: pd.DataFrame) -> pd.DataFrame:
    """Fusionne dépenses réelles et budget alloué pour calculer les écarts."""
    merged = pd.merge(
        budgets, actuals,
        left_on=["month", "cost_center"], right_on=["month", "cost_center"],
        how="left",
    )
    merged["actual_spend"] = merged["actual_spend"].fillna(0.0)
    merged["variance"] = merged["actual_spend"] - merged["budgeted_amount"]
    merged["variance_pct"] = (
        merged["variance"] / merged["budgeted_amount"].replace(0, pd.NA)
    ) * 100
    return merged


def load_and_prepare() -> dict:
    """Point d'entrée unique : charge, nettoie et prépare toutes les données.

    Retourne un dict contenant les DataFrames prêts à l'emploi et le rapport
    de nettoyage, pour que les autres modules n'aient jamais à relire les
    fichiers bruts.
    """
    raw_transactions = load_transactions()
    budgets = load_budgets()

    transactions, cleaning_report = clean_transactions(raw_transactions)
    actuals = monthly_actuals(transactions)
    budget_vs_actual = merge_actuals_and_budget(actuals, budgets)

    return {
        "transactions": transactions,
        "budgets": budgets,
        "actuals": actuals,
        "budget_vs_actual": budget_vs_actual,
        "cleaning_report": cleaning_report,
    }


if __name__ == "__main__":
    result = load_and_prepare()
    r = result["cleaning_report"]
    print(f"Lignes avant nettoyage : {r.rows_before}")
    print(f"Lignes après nettoyage : {r.rows_after}")
    print(f"Doublons supprimés     : {r.duplicates_removed}")
    print(f"Valeurs manquantes comblées : {r.missing_values_filled}")
    print(result["budget_vs_actual"].head())
