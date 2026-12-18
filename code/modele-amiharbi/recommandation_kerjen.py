"""recommandation_kerjen.py - recommandations d'achat de Kër Jën."""
import numpy as np
import pandas as pd
from donnees_kerjen import PRODUITS
from previsions_kerjen import table_prevision, ajuster, DEBUT_TEST

VALIDATION = pd.Timestamp("2025-01-01")


def couts_unitaires(part_perdue=0.5, facteur_manque=1.0):
    """Coût d'un kg en surplus et d'un kg manquant, ratio critique."""
    P = PRODUITS[["achat_kg", "vente_kg"]].copy()
    P["c_surplus"] = part_perdue * P["achat_kg"]
    P["c_manque"] = facteur_manque * (P["vente_kg"] - P["achat_kg"])
    P["ratio"] = P["c_manque"] / (P["c_manque"] + P["c_surplus"])
    return P


def cout(commande, demande, c_surplus, c_manque):
    """Coût des erreurs d'achat, ligne par ligne."""
    surplus = np.maximum(commande - demande, 0)
    manque = np.maximum(demande - commande, 0)
    return surplus * c_surplus + manque * c_manque


def erreurs_validation():
    """Erreurs de prévision (en log) sur une période jamais apprise."""
    d = table_prevision()
    v = ajuster(d[d["date"] < DEBUT_TEST], debut=VALIDATION)
    v["erreur"] = np.log1p(v["kg"]) - np.log1p(v["lineaire"])
    return v[["produit", "erreur"]]


def politiques_achat(P=None):
    """Quatre règles d'achat sur la période de test."""
    P = couts_unitaires() if P is None else P
    d = table_prevision()
    r = ajuster(d).merge(d[["date", "produit", "lag7"]],
                         on=["date", "produit"])
    err = erreurs_validation()
    ajust = err.groupby("produit")["erreur"].apply(
        lambda e: np.quantile(e, P.loc[e.name, "ratio"]))
    r = r.rename(columns={"lag7": "semaine_passee",
                          "lineaire": "prevision"})
    r["optimale"] = np.expm1(np.log1p(r["prevision"])
                             + r["produit"].map(ajust)).clip(lower=0)
    return r.join(P[["c_surplus", "c_manque", "ratio"]], on="produit")
