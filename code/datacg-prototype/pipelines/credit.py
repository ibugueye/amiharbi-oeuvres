"""Atelier 2 — Scoring crédit microfinance (classification binaire).

Adapté du script `analyse.py` écrit pour le livre (Baobab Épargne, chapitre 33) :
régression logistique vs forêt aléatoire, comparées par AUC, avec la conclusion
volontairement conservée telle quelle (le modèle le plus simple l'emporte souvent).
"""
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, roc_curve,
)
from sklearn.preprocessing import StandardScaler

from .common import valider_colonnes

TITRE = "Scoring crédit"
SOUS_TITRE = "Baobab Épargne — classification"
DESCRIPTION = (
    "Estimer le risque de défaut d'un dossier de microcrédit à partir du profil du "
    "client, de son secteur d'activité et de son historique de remboursement."
)
FICHIER_DEFAUT = "credit_baobab.csv"
COLONNES_REQUISES = [
    "client_id", "age", "anciennete_activite_mois", "revenu_mensuel_kfcfa",
    "montant_demande_kfcfa", "nb_prets_precedents", "nb_incidents_precedents",
    "a_garantie", "membre_groupe_caution", "epargne_prealable_kfcfa",
    "secteur_activite", "region", "defaut",
]


def run(df: pd.DataFrame) -> dict:
    valider_colonnes(df, COLONNES_REQUISES)
    df = df.copy()
    n_brut = len(df)
    taux_defaut = df["defaut"].mean() * 100

    n_missing = df["revenu_mensuel_kfcfa"].isna().sum()
    df = df.drop_duplicates(subset=["client_id"], keep="first")
    med_revenu = df.groupby("secteur_activite")["revenu_mensuel_kfcfa"].transform("median")
    df["revenu_mensuel_kfcfa"] = df["revenu_mensuel_kfcfa"].fillna(med_revenu)
    df = df.dropna(subset=["revenu_mensuel_kfcfa"])
    df["ratio_endettement"] = df["montant_demande_kfcfa"] / (df["revenu_mensuel_kfcfa"] * 12)

    sect_stats = (
        df.groupby("secteur_activite")["defaut"].agg(["mean", "count"]).round(3)
        .rename(columns={"mean": "taux_defaut", "count": "n_clients"})
        .sort_values("taux_defaut", ascending=False)
    )
    fig_sect, ax = plt.subplots(figsize=(7, 3.8))
    sect_stats["taux_defaut"].sort_values().plot(kind="barh", ax=ax, color="#a04a38")
    ax.set_xlabel("Taux de défaut")
    ax.set_title("Taux de défaut par secteur d'activité")
    fig_sect.tight_layout()

    df_model = pd.get_dummies(df, columns=["secteur_activite", "region"], prefix=["sect", "reg"])
    feature_cols = (
        ["age", "anciennete_activite_mois", "revenu_mensuel_kfcfa", "montant_demande_kfcfa",
         "nb_prets_precedents", "nb_incidents_precedents", "a_garantie", "membre_groupe_caution",
         "epargne_prealable_kfcfa", "ratio_endettement"]
        + [c for c in df_model.columns if c.startswith("sect_") or c.startswith("reg_")]
    )
    X = df_model[feature_cols]
    y = df_model["defaut"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    logreg = LogisticRegression(max_iter=1000, class_weight="balanced").fit(X_train_s, y_train)
    pred_log = logreg.predict(X_test_s)
    proba_log = logreg.predict_proba(X_test_s)[:, 1]

    rf = RandomForestClassifier(
        n_estimators=400, max_depth=6, min_samples_leaf=10, class_weight="balanced",
        random_state=42, n_jobs=-1,
    ).fit(X_train, y_train)
    pred_rf = rf.predict(X_test)
    proba_rf = rf.predict_proba(X_test)[:, 1]

    def report(name, y_pred, y_proba):
        return {
            "Modèle": name,
            "Exactitude": round(accuracy_score(y_test, y_pred), 3),
            "Précision": round(precision_score(y_test, y_pred), 3),
            "Rappel": round(recall_score(y_test, y_pred), 3),
            "F1": round(f1_score(y_test, y_pred), 3),
            "AUC": round(roc_auc_score(y_test, y_proba), 3),
        }

    metrics_df = pd.DataFrame([
        report("Régression logistique", pred_log, proba_log),
        report("Forêt aléatoire", pred_rf, proba_rf),
    ])

    fig_roc, ax2 = plt.subplots(figsize=(5, 5))
    for name, proba, color in [("Régression logistique", proba_log, "#223a63"), ("Forêt aléatoire", proba_rf, "#a04a38")]:
        fpr, tpr, _ = roc_curve(y_test, proba)
        auc = roc_auc_score(y_test, proba)
        ax2.plot(fpr, tpr, label=f"{name} (AUC={auc:.3f})", color=color)
    ax2.plot([0, 1], [0, 1], "k--", linewidth=0.8)
    ax2.set_xlabel("Taux de faux positifs")
    ax2.set_ylabel("Taux de vrais positifs")
    ax2.set_title("Courbes ROC")
    ax2.legend(fontsize=8)
    fig_roc.tight_layout()

    importances = pd.Series(rf.feature_importances_, index=feature_cols).sort_values(ascending=False).head(8)
    fig_imp, ax3 = plt.subplots(figsize=(7, 3.6))
    importances.sort_values().plot(kind="barh", ax=ax3, color="#a8762c")
    ax3.set_title("Importance des variables — forêt aléatoire")
    fig_imp.tight_layout()

    auc_log = metrics_df.loc[0, "AUC"]
    auc_rf = metrics_df.loc[1, "AUC"]
    meilleur = "la régression logistique" if auc_log >= auc_rf else "la forêt aléatoire"
    narration = (
        f"Sur {n_brut} dossiers ({taux_defaut:.1f}% de défauts, {n_missing} revenu(s) manquant(s) imputé(s)), "
        f"{meilleur} obtient la meilleure AUC ({max(auc_log, auc_rf):.3f} contre {min(auc_log, auc_rf):.3f}). "
        "Un modèle plus sophistiqué ne l'emporte pas systématiquement : à AUC comparable, privilégier le "
        "modèle le plus interprétable — un enjeu réglementaire dans le crédit, où un refus doit pouvoir être justifié."
    )

    return {
        "titre": TITRE,
        "n_lignes": len(df),
        "table_regions": sect_stats,
        "metrics": metrics_df,
        "figures": [
            ("Taux de défaut par secteur", fig_sect),
            ("Courbes ROC", fig_roc),
            ("Importance des variables", fig_imp),
        ],
        "narration": narration,
    }
