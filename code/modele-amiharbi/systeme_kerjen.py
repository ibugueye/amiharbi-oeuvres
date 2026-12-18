"""systeme_kerjen.py - le traitement du soir de Kër Jën."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from donnees_kerjen import PRODUITS
from previsions_kerjen import table_prevision, ajuster
from recommandation_kerjen import couts_unitaires
from tables_kerjen import table_attrition, table_clients

NOBLES = PRODUITS.index[PRODUITS["famille"] == "noble"]
EFFICACITE, COUT_VISITE, MARGE = 0.20, 25_000, 0.22


def parametres_achat():
    """Coûts validés par la direction : manque doublé pour les nobles."""
    P = couts_unitaires()
    P.loc[NOBLES, "c_manque"] *= 2
    P["ratio"] = P["c_manque"] / (P["c_manque"] + P["c_surplus"])
    return P


def fiche_achat(jour):
    """Prévision et commande recommandée pour le jour donné."""
    jour = pd.Timestamp(jour)
    d = table_prevision()
    d = d[d["date"] <= jour]
    prev = ajuster(d, debut=jour)
    # erreurs des six derniers mois, prévus sans les avoir appris
    debut_val = jour - pd.Timedelta(days=182)
    val = ajuster(d[d["date"] < jour], debut=debut_val)
    val["erreur"] = np.log1p(val["kg"]) - np.log1p(val["lineaire"])
    P = parametres_achat()
    q = pd.DataFrame({
        prod: {"bas": np.quantile(e, 0.1), "haut": np.quantile(e, 0.9),
               "decalage": np.quantile(e, P.loc[prod, "ratio"])}
        for prod, e in val.groupby("produit")["erreur"]}).T
    f = prev[["produit", "lineaire", "fete"]].set_index("produit").join(q)
    log_p = np.log1p(f["lineaire"])
    return pd.DataFrame({
        "prevision": f["lineaire"],
        "commande": np.expm1(log_p + f["decalage"]).clip(lower=0),
        "bas": np.expm1(log_p + f["bas"]),
        "haut": np.expm1(log_p + f["haut"]),
        "fete": f["fete"].astype(bool)}).round(0)


def liste_retention(jour):
    """Clients à visiter : gain attendu positif, du plus au moins rentable."""
    jour = pd.Timestamp(jour)
    fin_appr = jour - pd.Timedelta(days=91)
    T = table_attrition(fin=fin_appr)
    C = table_clients(jour)
    for t in (T, C):
        t["log_recence"] = np.log1p(t["recence_j"])
        t["log_ecart"] = np.log(t["ecart_moyen_j"])
    X = ["log_recence", "log_ecart"]
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    m.fit(T[X], T["parti"])
    C["risque"] = m.predict_proba(C[X])[:, 1]
    C["valeur"] = 2 * C["ca_total"] * MARGE
    C["gain_attendu"] = C["risque"] * EFFICACITE * C["valeur"] - COUT_VISITE
    C = C[C["gain_attendu"] > 0].sort_values("gain_attendu",
                                             ascending=False)
    return C[["segment", "zone", "recence_j", "risque", "gain_attendu"]]
