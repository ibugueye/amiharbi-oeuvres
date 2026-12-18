"""Code du chapitre 02-modele - Le modèle AMIHARBI (Amiharbi Gueye)."""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

etapes = [("A", "Acquisition"), ("M", "Modélisation"),
          ("I", "Intelligence\nanalytique"), ("H", "Hybridation\nhumain-IA"),
          ("A", "Analyse\nprédictive"), ("R", "Recommandation"),
          ("B", "Business\ndecision"), ("I", "Impact\néconomique")]
blocs = ["#257de0"] * 2 + ["#00b894"] * 4 + ["#f47230"] * 2
fig, ax = plt.subplots(figsize=(6.4, 3.0))
ax.set_xlim(0, 16); ax.set_ylim(0, 6); ax.axis("off")
for k, ((lettre, nom), c) in enumerate(zip(etapes, blocs)):
    x = 0.2 + k * 2
    ax.add_patch(FancyBboxPatch((x, 2.2), 1.6, 1.8,
                 boxstyle="round,pad=0.05,rounding_size=0.2",
                 fc=c, ec="none", alpha=0.9))
    ax.text(x + 0.8, 3.45, lettre, ha="center", va="center",
            fontsize=18, color="white", fontweight="bold")
    ax.text(x + 0.8, 2.65, nom, ha="center", va="center", fontsize=6.3,
            color="white", linespacing=1.0)
    if k < 7:
        ax.annotate("", xy=(x + 2.0, 3.1), xytext=(x + 1.65, 3.1),
                    arrowprops=dict(arrowstyle="-|>", color="#555555"))
for x0, x1, nom, c in [(0.2, 3.8, "DONNÉES", "#257de0"),
                       (4.2, 11.8, "INTELLIGENCE", "#00b894"),
                       (12.2, 15.8, "DÉCISION", "#f47230")]:
    ax.plot([x0, x1], [4.5, 4.5], color=c, lw=3)
    ax.text((x0 + x1) / 2, 4.85, nom, ha="center", fontsize=8,
            color=c, fontweight="bold")
ax.annotate("", xy=(1.0, 2.1), xytext=(15.0, 2.1),
            arrowprops=dict(arrowstyle="-|>", color="#9a9a9a",
                            connectionstyle="arc3,rad=0.25", lw=1.2))
ax.text(8, 0.55, "boucle d'amélioration : l'impact mesuré oriente "
        "les données à collecter", ha="center", fontsize=7,
        color="#555555", style="italic")

import pandas as pd
from donnees_kerjen import PRODUITS, clients, ventes

pd.set_option("display.width", 78)
print(PRODUITS)
cl = clients()
print(cl[["segment", "zone", "freq_semaine", "debut", "fin"]].head())
v = ventes()
print(v.head())
print(f"{len(v):,} lignes de commande, {v['commande'].nunique():,}"
      f" commandes, du {v['date'].min():%d/%m/%Y} au"
      f" {v['date'].max():%d/%m/%Y}")

plt.show()
