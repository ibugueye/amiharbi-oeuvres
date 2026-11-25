"""Atelier 1 — Prévision des ventes hebdomadaires par dépôt régional.

Adapté du script `analyse.py` écrit pour le livre (Teranga Distribution, chapitre 33) :
même pipeline (nettoyage -> exploration -> régression linéaire vs forêt aléatoire ->
évaluation -> importance des variables), refactoré en fonction pure `run(df)` afin
d'être appelable sur un jeu de données pédagogique ou sur un fichier importé par
l'utilisateur.
"""
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score

from .common import valider_colonnes

TITRE = "Prévision des ventes"
SOUS_TITRE = "Teranga Distribution — régression"
DESCRIPTION = (
    "Prévoir les ventes journalières par dépôt régional à partir du calendrier "
    "commercial (promotions, Ramadan, Tabaski, rentrée scolaire, saison des pluies)."
)
FICHIER_DEFAUT = "ventes_teranga.csv"
COLONNES_REQUISES = [
    "date", "region", "ventes_kfcfa", "promotion", "ramadan",
    "tabaski_proche", "rentree_scolaire", "saison_pluies",
]


def run(df: pd.DataFrame) -> dict:
    valider_colonnes(df, COLONNES_REQUISES)
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    n_brut = len(df)

    # --- nettoyage ---
    n_dup = df.duplicated(subset=["date", "region"]).sum()
    df = df.drop_duplicates(subset=["date", "region"], keep="first")
    n_missing = df["ventes_kfcfa"].isna().sum()
    df["dow"] = df["date"].dt.dayofweek
    med = df.groupby(["region", "dow"])["ventes_kfcfa"].transform("median")
    df["ventes_kfcfa"] = df["ventes_kfcfa"].fillna(med)
    df = df.dropna(subset=["ventes_kfcfa"])

    # --- exploration ---
    region_stats = (
        df.groupby("region")["ventes_kfcfa"].agg(["mean", "std", "min", "max"]).round(1)
        .sort_values("mean", ascending=False)
    )
    ramadan_effect = df.groupby("ramadan")["ventes_kfcfa"].mean()
    pct_ramadan = (ramadan_effect.get(1, float("nan")) / ramadan_effect.get(0, 1) - 1) * 100 if 1 in ramadan_effect.index and 0 in ramadan_effect.index else None

    weekly = df.set_index("date").groupby("region").resample("W")["ventes_kfcfa"].sum().reset_index()
    fig_serie, ax = plt.subplots(figsize=(8.5, 4))
    for region in df["region"].unique():
        sub = weekly[weekly["region"] == region]
        ax.plot(sub["date"], sub["ventes_kfcfa"], label=region, linewidth=1.3)
    ax.set_title("Ventes hebdomadaires par dépôt régional")
    ax.set_ylabel("Ventes (kFCFA / semaine)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)
    fig_serie.tight_layout()

    # --- modélisation ---
    df["mois"] = df["date"].dt.month
    df["jour_annee"] = df["date"].dt.dayofyear
    df_model = pd.get_dummies(df, columns=["region"], prefix="region")
    feature_cols = (
        ["dow", "mois", "jour_annee", "promotion", "ramadan", "tabaski_proche",
         "rentree_scolaire", "saison_pluies"]
        + [c for c in df_model.columns if c.startswith("region_")]
    )
    X = df_model[feature_cols]
    y = df_model["ventes_kfcfa"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    lin = LinearRegression().fit(X_train, y_train)
    pred_lin = lin.predict(X_test)
    rf = RandomForestRegressor(n_estimators=300, max_depth=8, random_state=42, n_jobs=-1).fit(X_train, y_train)
    pred_rf = rf.predict(X_test)

    def report(name, y_pred):
        return {
            "Modèle": name,
            "MAE (kFCFA)": round(mean_absolute_error(y_test, y_pred), 1),
            "MAPE (%)": round(mean_absolute_percentage_error(y_test, y_pred) * 100, 2),
            "R²": round(r2_score(y_test, y_pred), 3),
        }

    metrics_df = pd.DataFrame([report("Régression linéaire", pred_lin), report("Forêt aléatoire", pred_rf)])

    importances = pd.Series(rf.feature_importances_, index=feature_cols).sort_values(ascending=False).head(8)
    fig_imp, ax2 = plt.subplots(figsize=(7, 3.6))
    importances.sort_values().plot(kind="barh", ax=ax2, color="#223a63")
    ax2.set_title("Importance des variables — forêt aléatoire")
    fig_imp.tight_layout()

    fig_scatter, ax3 = plt.subplots(figsize=(5, 5))
    ax3.scatter(y_test, pred_rf, alpha=0.35, s=14, color="#223a63")
    lims = [0, max(y_test.max(), pred_rf.max())]
    ax3.plot(lims, lims, "r--", linewidth=1)
    ax3.set_xlabel("Ventes réelles (kFCFA)")
    ax3.set_ylabel("Ventes prédites (kFCFA)")
    ax3.set_title("Prévision vs réalité — forêt aléatoire")
    fig_scatter.tight_layout()

    meilleur = metrics_df.loc[metrics_df["MAE (kFCFA)"].idxmin(), "Modèle"]
    narration = (
        f"Sur {n_brut} lignes importées ({n_dup} doublon(s) retiré(s), {n_missing} valeur(s) manquante(s) "
        f"imputée(s) par la médiane régionale), le modèle **{meilleur}** obtient l'erreur la plus faible. "
    )
    if pct_ramadan is not None:
        narration += f"Les ventes progressent de {pct_ramadan:+.1f}% en moyenne pendant le Ramadan. "
    narration += (
        "La variable la plus déterminante pour la forêt aléatoire est "
        f"« {importances.idxmax()} »."
    )

    return {
        "titre": TITRE,
        "n_lignes": len(df),
        "table_regions": region_stats,
        "metrics": metrics_df,
        "figures": [
            ("Ventes hebdomadaires par région", fig_serie),
            ("Importance des variables", fig_imp),
            ("Prévision vs réalité", fig_scatter),
        ],
        "narration": narration,
    }
