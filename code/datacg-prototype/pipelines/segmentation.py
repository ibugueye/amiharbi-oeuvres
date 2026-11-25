"""Atelier 3 — Segmentation de la clientèle (clustering K-means).

Adapté du script `analyse.py` écrit pour le livre (Teranga Distribution, chapitre 33) :
choix de k par score de silhouette, puis caractérisation métier automatique des
segments à partir de leurs statistiques (délai de paiement, fréquence, valeur annuelle).
"""
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA

from .common import valider_colonnes

TITRE = "Segmentation clientèle"
SOUS_TITRE = "Teranga Distribution — clustering"
DESCRIPTION = (
    "Regrouper les points de vente clients en segments homogènes de comportement "
    "d'achat, pour adapter les conditions commerciales et le suivi de trésorerie."
)
FICHIER_DEFAUT = "clients_teranga.csv"
COLONNES_REQUISES = [
    "client_id", "montant_moyen_commande_kfcfa", "frequence_commande_mensuelle",
    "montant_annuel_kfcfa", "anciennete_mois", "taux_retour_marchandise",
    "delai_paiement_moyen_jours", "type_pdv",
]
FEATURES = [
    "montant_moyen_commande_kfcfa", "frequence_commande_mensuelle", "anciennete_mois",
    "taux_retour_marchandise", "delai_paiement_moyen_jours",
]


def run(df: pd.DataFrame) -> dict:
    valider_colonnes(df, COLONNES_REQUISES)
    df = df.copy()
    n_brut = len(df)
    df = df.drop_duplicates(subset=["client_id"], keep="first").dropna(subset=FEATURES)

    X = df[FEATURES].copy()
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    K_range = range(2, 9)
    inertias, silhouettes = [], []
    for k in K_range:
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X_scaled)
        inertias.append(km.inertia_)
        silhouettes.append(silhouette_score(X_scaled, labels))

    fig_choix, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 3.6))
    ax1.plot(list(K_range), inertias, marker="o", color="#223a63")
    ax1.set_xlabel("Nombre de segments (k)")
    ax1.set_ylabel("Inertie intra-cluster")
    ax1.set_title("Méthode du coude")
    ax2.plot(list(K_range), silhouettes, marker="o", color="#a04a38")
    ax2.set_xlabel("Nombre de segments (k)")
    ax2.set_ylabel("Score de silhouette")
    ax2.set_title("Score de silhouette")
    fig_choix.tight_layout()

    k_final = 4
    km_final = KMeans(n_clusters=k_final, random_state=42, n_init=10)
    df["segment"] = km_final.fit_predict(X_scaled)
    sil_final = silhouette_score(X_scaled, df["segment"])

    profil = df.groupby("segment")[FEATURES + ["montant_annuel_kfcfa"]].mean().round(1)
    tailles = df["segment"].value_counts().sort_index()
    profil["nb_clients"] = tailles
    profil["part_pct"] = (tailles / len(df) * 100).round(1)
    profil = profil.sort_values("montant_annuel_kfcfa", ascending=False)

    noms, restants = {}, list(profil.index)
    seg_surveiller = profil.loc[restants, "delai_paiement_moyen_jours"].idxmax()
    noms[seg_surveiller] = "Clients à surveiller (paiement lent)"
    restants.remove(seg_surveiller)
    seg_fidele = profil.loc[restants, "frequence_commande_mensuelle"].idxmax()
    noms[seg_fidele] = "Clients fidèles petits volumes"
    restants.remove(seg_fidele)
    seg_premium = profil.loc[restants, "montant_annuel_kfcfa"].idxmax()
    noms[seg_premium] = "Clients premium fiables"
    restants.remove(seg_premium)
    for seg_id in restants:
        noms[seg_id] = "Clients occasionnels"
    df["segment_nom"] = df["segment"].map(noms)
    profil.index = [noms[i] for i in profil.index]

    pca = PCA(n_components=2)
    X_pca = pca.fit_transform(X_scaled)
    fig_pca, ax3 = plt.subplots(figsize=(6.5, 5))
    colors = ["#223a63", "#a04a38", "#3f7d5c", "#a8762c"]
    for seg_id in sorted(df["segment"].unique()):
        mask = df["segment"] == seg_id
        ax3.scatter(X_pca[mask, 0], X_pca[mask, 1], s=14, alpha=0.6,
                    color=colors[seg_id % len(colors)], label=noms[seg_id])
    ax3.set_xlabel(f"Composante 1 ({pca.explained_variance_ratio_[0]*100:.1f}%)")
    ax3.set_ylabel(f"Composante 2 ({pca.explained_variance_ratio_[1]*100:.1f}%)")
    ax3.set_title("Segmentation — projection ACP")
    ax3.legend(fontsize=7, loc="best")
    fig_pca.tight_layout()

    fig_valeur, ax4 = plt.subplots(figsize=(7, 3.6))
    profil["montant_annuel_kfcfa"].sort_values().plot(kind="barh", ax=ax4, color="#223a63")
    ax4.set_xlabel("Montant annuel moyen (kFCFA)")
    ax4.set_title("Valeur annuelle moyenne par segment")
    fig_valeur.tight_layout()

    seg_principal = profil["nb_clients"].idxmax()
    narration = (
        f"Sur {n_brut} points de vente clients, {k_final} segments se distinguent nettement "
        f"(score de silhouette = {sil_final:.3f}). Le segment le plus nombreux est « {seg_principal} » "
        f"({profil.loc[seg_principal, 'part_pct']:.1f}% des clients)."
    )

    return {
        "titre": TITRE,
        "n_lignes": len(df),
        "table_regions": profil,
        "metrics": pd.DataFrame([{"Segments retenus (k)": k_final, "Score de silhouette": round(sil_final, 3)}]),
        "figures": [
            ("Choix du nombre de segments", fig_choix),
            ("Projection ACP des segments", fig_pca),
            ("Valeur annuelle par segment", fig_valeur),
        ],
        "narration": narration,
    }
