"""Atelier 4 — Prévision du rendement agricole (régression, données météo).

Adapté du script `analyse.py` écrit pour le livre (bassin arachidier, chapitre 22) :
trois modèles comparés (linéaire, forêt aléatoire, gradient boosting), le meilleur
étant retenu automatiquement par MAE sur le jeu de test.
"""
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score

from .common import valider_colonnes

TITRE = "Rendement agricole"
SOUS_TITRE = "Coopérative bassin arachidier — régression"
DESCRIPTION = (
    "Prévoir le rendement d'une parcelle (kg/ha) à partir de la pluviométrie, du sol "
    "et des pratiques agricoles, pour anticiper la production et le besoin de financement."
)
FICHIER_DEFAUT = "rendement_agricole.csv"
COLONNES_REQUISES = [
    "parcelle_id", "superficie_ha", "pluviometrie_mm", "nb_jours_pluie",
    "temperature_moy_c", "utilise_engrais", "utilise_semence_amelioree",
    "acces_conseil_agricole", "indice_qualite_sol", "zone", "culture", "rendement_kg_ha",
]


def run(df: pd.DataFrame) -> dict:
    valider_colonnes(df, COLONNES_REQUISES)
    df = df.copy()
    n_brut = len(df)

    n_missing = df["pluviometrie_mm"].isna().sum()
    df = df.drop_duplicates(subset=["parcelle_id"], keep="first")
    med_pluvio = df.groupby("zone")["pluviometrie_mm"].transform("median")
    df["pluviometrie_mm"] = df["pluviometrie_mm"].fillna(med_pluvio)
    df = df.dropna(subset=["pluviometrie_mm"])

    rendement_culture = df.groupby("culture")["rendement_kg_ha"].agg(["mean", "std", "count"]).round(1)
    eng = df.groupby("utilise_engrais")["rendement_kg_ha"].mean()
    pct_engrais = (eng.get(1, float("nan")) / eng.get(0, 1) - 1) * 100 if 1 in eng.index and 0 in eng.index else None

    fig_scatter, ax = plt.subplots(figsize=(7.5, 4.2))
    colors = {"Arachide": "#a8762c", "Mil": "#3f7d5c", "Niébé": "#a04a38"}
    for c in df["culture"].unique():
        sub = df[df["culture"] == c]
        ax.scatter(sub["pluviometrie_mm"], sub["rendement_kg_ha"], s=10, alpha=0.45,
                   label=c, color=colors.get(c, "#223a63"))
    ax.set_xlabel("Pluviométrie (mm)")
    ax.set_ylabel("Rendement (kg/ha)")
    ax.set_title("Rendement vs pluviométrie, par culture")
    ax.legend(fontsize=8)
    fig_scatter.tight_layout()

    df_model = pd.get_dummies(df, columns=["zone", "culture"], prefix=["zone", "culture"])
    feature_cols = (
        ["superficie_ha", "pluviometrie_mm", "nb_jours_pluie", "temperature_moy_c",
         "utilise_engrais", "utilise_semence_amelioree", "acces_conseil_agricole", "indice_qualite_sol"]
        + [c for c in df_model.columns if c.startswith("zone_") or c.startswith("culture_")]
    )
    X = df_model[feature_cols]
    y = df_model["rendement_kg_ha"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    lin = LinearRegression().fit(X_train, y_train)
    rf = RandomForestRegressor(n_estimators=400, max_depth=7, min_samples_leaf=5, random_state=42, n_jobs=-1).fit(X_train, y_train)
    gbr = GradientBoostingRegressor(n_estimators=250, max_depth=3, learning_rate=0.05, random_state=42).fit(X_train, y_train)

    def report(name, model):
        pred = model.predict(X_test)
        return {
            "Modèle": name,
            "MAE (kg/ha)": round(mean_absolute_error(y_test, pred), 1),
            "MAPE (%)": round(mean_absolute_percentage_error(y_test, pred) * 100, 2),
            "R²": round(r2_score(y_test, pred), 3),
        }, pred

    r_lin, pred_lin = report("Régression linéaire", lin)
    r_rf, pred_rf = report("Forêt aléatoire", rf)
    r_gbr, pred_gbr = report("Gradient boosting", gbr)
    metrics_df = pd.DataFrame([r_lin, r_rf, r_gbr])

    best_row = metrics_df.loc[metrics_df["MAE (kg/ha)"].idxmin()]
    best_model = {"Régression linéaire": lin, "Forêt aléatoire": rf, "Gradient boosting": gbr}[best_row["Modèle"]]
    best_pred = {"Régression linéaire": pred_lin, "Forêt aléatoire": pred_rf, "Gradient boosting": pred_gbr}[best_row["Modèle"]]

    fig_imp = None
    if hasattr(best_model, "feature_importances_"):
        importances = pd.Series(best_model.feature_importances_, index=feature_cols).sort_values(ascending=False).head(8)
        fig_imp, ax2 = plt.subplots(figsize=(7, 3.6))
        importances.sort_values().plot(kind="barh", ax=ax2, color="#3f7d5c")
        ax2.set_title(f"Importance des variables — {best_row['Modèle']}")
        fig_imp.tight_layout()

    fig_pred, ax3 = plt.subplots(figsize=(5, 5))
    ax3.scatter(y_test, best_pred, alpha=0.35, s=14, color="#3f7d5c")
    lims = [0, max(y_test.max(), best_pred.max())]
    ax3.plot(lims, lims, "r--", linewidth=1)
    ax3.set_xlabel("Rendement réel (kg/ha)")
    ax3.set_ylabel("Rendement prédit (kg/ha)")
    ax3.set_title(f"Prévision vs réalité — {best_row['Modèle']}")
    fig_pred.tight_layout()

    narration = (
        f"Sur {n_brut} parcelles ({n_missing} valeur(s) de pluviométrie imputée(s) par zone), "
        f"le modèle **{best_row['Modèle']}** obtient la meilleure erreur (MAE = {best_row['MAE (kg/ha)']} kg/ha). "
    )
    if pct_engrais is not None:
        narration += f"L'usage d'engrais est associé à {pct_engrais:+.1f}% de rendement en moyenne."

    figures = [("Rendement vs pluviométrie", fig_scatter)]
    if fig_imp is not None:
        figures.append(("Importance des variables", fig_imp))
    figures.append(("Prévision vs réalité", fig_pred))

    return {
        "titre": TITRE,
        "n_lignes": len(df),
        "table_regions": rendement_culture,
        "metrics": metrics_df,
        "figures": figures,
        "narration": narration,
    }
