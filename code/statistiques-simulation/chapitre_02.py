"""Chapitre 2 - Décrire les données
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from donnees_ngor import debarquements

pd.set_option("display.width", 78)
pd.set_option("display.precision", 2)
deb = debarquements()

eff = deb["espece"].value_counts()
freq = deb["espece"].value_counts(normalize=True)
print(pd.DataFrame({"effectif": eff, "fréquence": freq.round(3)}))

tonnage = deb.groupby("espece")["prise_kg"].sum()
part_t = (tonnage / tonnage.sum()).reindex(freq.index)

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.8), sharey=True)
axes[0].barh(freq.index, freq.values, color="#257de0")
axes[0].set_title("en nombre de sorties", loc="left")
axes[1].barh(part_t.index, part_t.values, color="#f47230")
axes[1].set_title("en tonnage", loc="left")
for ax in axes:
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
axes[0].invert_yaxis()

ligne = deb.loc[deb["engin"] == "ligne", "prise_kg"]
print(f"n       = {ligne.size}")
print(f"moyenne = {ligne.mean():.1f} kg")
print(f"médiane = {ligne.median():.1f} kg")

erronee = pd.concat([ligne, pd.Series([4800.0])])
print(f"moyenne : {ligne.mean():.2f} -> {erronee.mean():.2f}")
print(f"médiane : {ligne.median():.2f} -> {erronee.median():.2f}")

for nom, s in [("sans erreur", ligne), ("avec erreur", erronee)]:
    print(nom, "-> moyenne tronquée à 5 % :",
          round(stats.trim_mean(s, 0.05), 2))

simple = deb["prix_kg"].mean()
pondere = np.average(deb["prix_kg"], weights=deb["prise_kg"])
print(f"prix moyen simple   : {simple:7.0f} FCFA/kg")
print(f"prix moyen pondéré  : {pondere:7.0f} FCFA/kg")

def dispersion(s):
    return pd.Series({
        "moyenne": s.mean(),
        "écart-type": s.std(),
        "IQR": s.quantile(0.75) - s.quantile(0.25),
        "MAD": stats.median_abs_deviation(s),
        "CV": s.std() / s.mean(),
    })

print(deb.groupby("engin")["prise_kg"].apply(dispersion).unstack())

ordres = [0.01, 0.10, 0.25, 0.50, 0.75, 0.90, 0.99]
q = deb.groupby("engin")["prise_kg"].quantile(ordres).unstack()
print(q.round(0))

engins = ["casier", "ligne", "filet"]
groupes = [deb.loc[deb["engin"] == e, "prise_kg"] for e in engins]

fig, ax = plt.subplots(figsize=(6, 2.8))
ax.boxplot(groupes, orientation="horizontal", widths=0.5,
           flierprops=dict(marker=".", markersize=3, alpha=0.3))
ax.set_yticks([1, 2, 3], engins)
ax.set_xscale("log")
ax.set_xlabel("prise (kg, échelle logarithmique)")

for regle in ["sturges", "fd"]:
    bornes = np.histogram_bin_edges(ligne, bins=regle)
    print(f"{regle:8s}: {len(bornes) - 1} classes")

print(f"asymétrie (kg)  : {stats.skew(ligne):.2f}")
print(f"asymétrie (log) : {stats.skew(np.log(ligne)):.2f}")
print(f"excès d'aplatissement (kg)  : {stats.kurtosis(ligne):.2f}")
print(f"excès d'aplatissement (log) : {stats.kurtosis(np.log(ligne)):.2f}")

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.7))
axes[0].hist(ligne, bins="fd", color="#257de0")
axes[0].set_xlabel("prise (kg)")
axes[0].set_xlim(0, 250)
axes[1].hist(np.log(ligne), bins="fd", color="#00b894")
axes[1].set_xlabel("log(prise)")
axes[0].set_ylabel("effectif")

fig, ax = plt.subplots(figsize=(6, 2.8))
grille = np.linspace(1.5, 7, 300)
for saison, coul in [("chaude", "#f47230"), ("froide", "#257de0")]:
    x = np.log(deb.query("engin == 'ligne' and saison == @saison")
               ["prise_kg"])
    ax.plot(grille, stats.gaussian_kde(x)(grille), color=coul,
            label=f"saison {saison}")
ax.set_xlabel("log(prise en kg)")
ax.set_ylabel("densité estimée")
ax.legend()

x = np.sort(ligne.to_numpy())
F = np.arange(1, x.size + 1) / x.size

fig, ax = plt.subplots(figsize=(6, 2.8))
ax.step(x, F, where="post")
ax.axhline(0.5, color="#9a9a9a", lw=0.8, ls="--")
ax.axvline(np.median(x), color="#9a9a9a", lw=0.8, ls="--")
ax.set_xscale("log")
ax.set_xlabel("prise (kg, échelle log)")
ax.set_ylabel("proportion cumulée")
print(f"Part des sorties à la ligne sous 30 kg : {(x <= 30).mean():.1%}")

jours = deb.groupby("date").agg(
    saison=("saison", "first"), mer=("mer", "first"),
    sorties=("pirogue", "size"), tonnes=("prise_kg", "sum"))
jours["tonnes"] /= 1000
tab = pd.crosstab(jours["saison"], jours["mer"], margins=True,
                  margins_name="total")
print(tab)
profils = pd.crosstab(jours["saison"], jours["mer"], normalize="index")
print((100 * profils).round(1))      # en pourcentage

r, _ = stats.pearsonr(jours["sorties"], jours["tonnes"])
rho, _ = stats.spearmanr(jours["sorties"], jours["tonnes"])
print(f"sorties ~ tonnes : Pearson r = {r:.3f}, Spearman = {rho:.3f}")

filet = deb[deb["engin"] == "filet"]
r2, _ = stats.pearsonr(filet["equipage"], filet["prise_kg"])
print(f"équipage ~ prise (filets) : Pearson r = {r2:.3f}")

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.8))
axes[0].scatter(jours["sorties"], jours["tonnes"], s=8, alpha=0.6)
axes[0].set_xlabel("sorties du jour")
axes[0].set_ylabel("tonnes du jour")
axes[1].scatter(filet["equipage"], filet["prise_kg"], s=4, alpha=0.25,
                color="#f47230")
axes[1].set_yscale("log")
axes[1].set_xlabel("taille de l'équipage (filets)")
axes[1].set_ylabel("prise (kg, log)")

piv = deb.pivot_table(index="mois", columns="engin",
                      values="prise_kg", aggfunc="median")
print(piv.round(0))
