"""Code du chapitre 08-recommandation - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

pd.set_option("display.width", 78)

from recommandation_kerjen import couts_unitaires
P = couts_unitaires()
print(P.round(2).to_string())

from recommandation_kerjen import politiques_achat
r = politiques_achat()
cols = ["date", "produit", "kg", "semaine_passee", "reference",
        "prevision", "optimale"]
print(r.loc[r["produit"] == "thiof", cols].head().round(0)
      .to_string(index=False))

from recommandation_kerjen import cout
regles = ["semaine_passee", "reference", "prevision", "optimale"]
for c in regles:
    r["cout_" + c] = cout(r[c], r["kg"], r["c_surplus"], r["c_manque"])
tab = r.groupby("produit")[["cout_" + c for c in regles]].sum() / 1e6
tab.columns = regles
tab.loc["TOTAL"] = tab.sum()
print("coût des erreurs d'achat, second semestre 2025 (M FCFA)")
print(tab.round(1).to_string())

for c in ["reference", "prevision", "optimale"]:
    rupture = (r[c] < r["kg"]).mean()
    invendu = np.maximum(r[c] - r["kg"], 0).sum() / 1000
    print(f"{c:10s} espèces-jours en rupture : {rupture:.0%}"
          f"   invendus : {invendu:5.1f} t")

from recommandation_kerjen import couts_unitaires, politiques_achat
for f in [1, 2, 3]:
    Pf = couts_unitaires(facteur_manque=f)
    rf = politiques_achat(Pf)
    c = cout(rf["optimale"], rf["kg"], rf["c_surplus"],
             rf["c_manque"]).sum() / 1e6
    c_ref = cout(rf["reference"], rf["kg"], rf["c_surplus"],
                 rf["c_manque"]).sum() / 1e6
    print(f"manque x{f} : ratio thiof {Pf.loc['thiof', 'ratio']:.2f}"
          f" | rupture {(rf['optimale'] < rf['kg']).mean():.0%}"
          f" | gain vs référence {c_ref - c:5.1f} M FCFA")

from tables_kerjen import table_attrition
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

T = table_attrition()
T["log_recence"] = np.log1p(T["recence_j"])
T["log_ecart"] = np.log(T["ecart_moyen_j"])
X_COLS = ["log_recence", "log_ecart"]
appr = T[T["date_ref"] < "2025-04-01"]
test = T[T["date_ref"] >= "2025-04-01"].copy()
modele = make_pipeline(StandardScaler(),
                       LogisticRegression(max_iter=1000))
modele.fit(appr[X_COLS], appr["parti"])
test["p"] = modele.predict_proba(test[X_COLS])[:, 1]

COUT, EFFICACITE, MARGE = 25_000, 0.30, 0.22
test["valeur"] = 2 * test["ca_total"] * MARGE
test["gain_attendu"] = test["p"] * EFFICACITE * test["valeur"] - COUT

def bilan(choix):
    s = test[choix]
    gain = (s["parti"] * EFFICACITE * s["valeur"]).sum() - COUT * len(s)
    return pd.Series({"contacts": len(s), "départs visés": s["parti"].sum(),
                      "gain réalisé (M)": round(gain / 1e6, 1)})

regles = {
    "tous les clients": test["p"] >= 0,
    "10 % les plus à risque": test["p"] >= test["p"].quantile(0.9),
    "gain attendu positif": test["gain_attendu"] > 0,
}
print(pd.DataFrame({k: bilan(v) for k, v in regles.items()}).T)

cible = test.groupby("segment").agg(
    situations=("p", "size"), risque_moyen=("p", "mean"),
    contactes=("gain_attendu", lambda g: (g > 0).sum()))
print(cible.round(3))

from recommandation_kerjen import erreurs_validation
q = erreurs_validation().groupby("produit")["erreur"].quantile([.1, .9])
jour = r[r["date"] == "2025-08-11"].copy()
bas = np.expm1(np.log1p(jour["prevision"])
               + jour["produit"].map(q.xs(0.1, level=1)))
haut = np.expm1(np.log1p(jour["prevision"])
                + jour["produit"].map(q.xs(0.9, level=1)))
jour["fourchette"] = (bas.round(-1).astype(int).astype(str) + "-"
                      + haut.round(-1).astype(int).astype(str))
jour["motif"] = np.where(jour["fete"] == 1, "veille de fête", "")
fiche = jour[["produit", "prevision", "optimale", "fourchette", "motif"]]
print("Fiche d'achat - lundi 11 août 2025 (kg)")
print(fiche.round(0).to_string(index=False))
