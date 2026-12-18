"""Code du chapitre 01-pourquoi - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from donnees_kerjen import ventes, PRODUITS

pd.set_option("display.width", 78)
v = ventes()
thiof = (v[v["produit"] == "thiof"].groupby("date")["kg"].sum()
         .reindex(pd.date_range("2024-01-01", "2025-12-31"), fill_value=0))
print(f"demande quotidienne de thiof : moyenne {thiof.mean():.0f} kg,"
      f" écart-type {thiof.std():.0f} kg")
print(f"jour le plus faible : {thiof.min():.0f} kg | le plus fort :"
      f" {thiof.max():.0f} kg")

fig, ax = plt.subplots(figsize=(6.2, 2.8))
ax.plot(thiof.index, thiof.values, lw=0.5, color="#9ac1ec")
ax.plot(thiof.index, thiof.rolling(28, center=True).mean(), lw=1.6)
ax.set_ylabel("kg vendus par jour")

achat, vente_px = PRODUITS.loc["thiof", ["achat_kg", "vente_kg"]]
cout_surplus = achat * 0.5          # perte par kg invendu
cout_manque = vente_px - achat      # marge perdue par kg manquant

def cout_regle(commande, demande):
    surplus = np.maximum(commande - demande, 0)
    manque = np.maximum(demande - commande, 0)
    return (surplus * cout_surplus + manque * cout_manque).sum()

d = thiof.to_numpy()
regles = {
    "quantité fixe (moyenne)": np.full_like(d, d.mean()),
    "quantité de la veille": np.r_[d[0], d[:-1]],
    "même jour, semaine passée": np.r_[d[:7], d[:-7]],
}
for nom, c in regles.items():
    print(f"{nom:27s} coût sur 2 ans : {cout_regle(c, d) / 1e6:6.1f}"
          " M FCFA")

niveaux = {"Données": 0.7, "Intelligence": 0.6, "Décision": 0.3}

def perf_produit(n):
    return np.prod(list(n.values()))

def perf_somme(n):
    return np.mean(list(n.values()))

print(f"situation de départ : produit {perf_produit(niveaux):.3f}"
      f" | somme {perf_somme(niveaux):.3f}")
for facteur in niveaux:
    n2 = {**niveaux, facteur: niveaux[facteur] + 0.2}
    gp = perf_produit(n2) / perf_produit(niveaux) - 1
    gs = perf_somme(n2) / perf_somme(niveaux) - 1
    print(f"+0,2 sur {facteur:12s} : gain {gp:+6.1%} (produit)"
          f" | {gs:+6.1%} (somme)")

v["ca"] = v["kg"] * v["prix_kg"]
from donnees_kerjen import clients
cl = clients()
par_segment = (v.merge(cl[["segment"]], left_on="client", right_index=True)
               .groupby("segment").agg(clients=("client", "nunique"),
                                       lignes=("kg", "size"),
                                       tonnes=("kg", "sum"),
                                       ca=("ca", "sum")))
par_segment["tonnes"] /= 1000
par_segment["ca"] /= 1e6
par_segment["part_ca"] = par_segment["ca"] / par_segment["ca"].sum()
print(par_segment.round(2).sort_values("ca", ascending=False))
print(f"chiffre d'affaires sur deux ans : {v['ca'].sum() / 1e9:.2f}"
      " milliards de FCFA")

plt.show()
