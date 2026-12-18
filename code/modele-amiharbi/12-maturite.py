"""Code du chapitre 12-maturite - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

pd.set_option("display.width", 78)

ETAPES = ["Acquisition", "Modélisation", "Intelligence", "Hybridation",
          "Analyse prédictive", "Recommandation", "Business decision",
          "Impact"]
maturite = pd.DataFrame({
    "debut_2025": [3, 2, 2, 4, 1, 1, 4, 3],
    "fin_2025":   [4, 4, 4, 4, 3, 3, 5, 4],
}, index=ETAPES)
maturite["progres"] = maturite["fin_2025"] - maturite["debut_2025"]
print(maturite)

angles = np.linspace(0, 2 * np.pi, len(ETAPES), endpoint=False)
fig, ax = plt.subplots(figsize=(4.6, 4.6), subplot_kw={"polar": True})
for col, couleur in [("debut_2025", "#9a9a9a"), ("fin_2025", "#3a6ea5")]:
    v = maturite[col].to_numpy()
    ax.plot(np.r_[angles, angles[0]], np.r_[v, v[0]], color=couleur, lw=2)
    ax.fill(np.r_[angles, angles[0]], np.r_[v, v[0]], color=couleur,
            alpha=0.15)
ax.set_xticks(angles, [e.replace(" ", "\n") for e in ETAPES], fontsize=8)
ax.set_ylim(0, 5)
ax.set_yticks([1, 2, 3, 4, 5])

FACTEURS = {"D": ["Acquisition", "Modélisation"],
            "A": ["Intelligence", "Analyse prédictive", "Recommandation"],
            "H": ["Hybridation", "Business decision", "Impact"]}
scores = pd.DataFrame({f: maturite.loc[e, ["debut_2025", "fin_2025"]]
                       .mean() / 5 for f, e in FACTEURS.items()}).T
print(scores.round(2))

cas = pd.DataFrame([
    ("achats quotidiens", 120, 4, "fait"),
    ("rétention clients", 35, 3, "fait"),
    ("prix de vente du jour", 90, 3, ""),
    ("tournées de livraison", 40, 4, ""),
    ("prévision export", 60, 2, ""),
    ("détection d'écarts de caisse", 15, 5, ""),
    ("fraîcheur et rotation du stock", 25, 4, ""),
    ("crédit aux poissonneries", 30, 2, ""),
], columns=["cas", "valeur_M", "faisabilite", "statut"])
cas["score"] = cas["valeur_M"] * cas["faisabilite"] / 5
print(cas.sort_values("score", ascending=False).to_string(index=False))

fig, ax = plt.subplots(figsize=(5.4, 3.6))
fait = cas["statut"] == "fait"
ax.scatter(cas.loc[~fait, "faisabilite"], cas.loc[~fait, "valeur_M"],
           s=40, color="#3a6ea5")
ax.scatter(cas.loc[fait, "faisabilite"], cas.loc[fait, "valeur_M"],
           s=40, color="#9a9a9a")
decalage = {"crédit aux poissonneries": (5, -9),
            "rétention clients": (5, 4)}
for _, c in cas.iterrows():
    ax.annotate(c["cas"], (c["faisabilite"], c["valeur_M"]), fontsize=7,
                xytext=decalage.get(c["cas"], (5, 3)),
                textcoords="offset points")
ax.axhline(50, color="#cccccc", lw=0.8)
ax.axvline(3.5, color="#cccccc", lw=0.8)
ax.set_xlim(1.5, 6.4)
ax.set_xlabel("faisabilité (1 à 5)")
ax.set_ylabel("valeur annuelle (M FCFA)")

registre = pd.DataFrame([
    {"modele": "demande_jour", "decision": "achats", "type": "Ridge log",
     "perf_ref": "WAPE 0,31", "revue": "trimestrielle"},
    {"modele": "depart_client", "decision": "rétention",
     "type": "logistique", "perf_ref": "AUC 0,91", "revue": "semestrielle"},
])
print(registre.to_string(index=False))

from tables_kerjen import demande_journaliere

d = demande_journaliere()
thiof = d[d["produit"] == "thiof"].set_index("date")["kg"]

def psi(reference, courant, classes=10):
    bornes = np.quantile(reference, np.linspace(0, 1, classes + 1))
    bornes[0], bornes[-1] = -np.inf, np.inf
    q = np.histogram(reference, bornes)[0] / len(reference)
    p = np.histogram(courant, bornes)[0] / len(courant)
    q, p = np.clip(q, 1e-4, None), np.clip(p, 1e-4, None)
    return float(np.sum((p - q) * np.log(p / q)))

ref = thiof["2024"]
for debut, fin in [("2025-01", "2025-03"), ("2025-04", "2025-06"),
                   ("2025-07", "2025-09"), ("2025-10", "2025-12")]:
    print(f"{debut} à {fin} : PSI = {psi(ref, thiof[debut:fin]):.3f}")

plt.show()
