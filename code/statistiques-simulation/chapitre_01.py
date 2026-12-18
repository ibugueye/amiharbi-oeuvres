"""Chapitre 1 - Python pour la statistique
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

pd.set_option("display.width", 78)
pd.set_option("display.max_columns", 8)
pd.set_option("display.precision", 2)
np.set_printoptions(precision=3, suppress=True)
print("NumPy", np.__version__, "| pandas", pd.__version__)

prises = np.array([120.5, 85.0, 230.2, 64.8, 150.0])  # kg par pirogue
print(prises)
print("type :", prises.dtype, "| forme :", prises.shape)
print(np.zeros(3), np.ones(3), np.arange(0, 10, 2))
print(np.linspace(0, 1, 5))

valeur = prises * 400          # FCFA, élément par élément
print(valeur)
print("Total :", valeur.sum(), "FCFA")
print("Prises > 100 kg :", prises[prises > 100])

print("somme   :", prises.sum())
print("moyenne :", prises.mean())
print("médiane :", np.median(prises))
print("écart-type (ddof=1) :", prises.std(ddof=1).round(2))
print("min, max :", prises.min(), prises.max())
print("rang du max :", prises.argmax())

# 3 pirogues (lignes) x 4 jours (colonnes), prises en kg
m = np.array([[120,  95, 130, 110],
              [ 60,  75,  40,  80],
              [200, 180, 220, 210]])
print("total par jour     :", m.sum(axis=0))
print("moyenne par pirogue:", m.mean(axis=1))

rng = np.random.default_rng(2026)     # 2026 est la « graine »
print(rng.random(4))                  # uniformes sur [0, 1[
print(rng.integers(1, 7, size=10))    # dix lancers de dé
print(rng.normal(loc=50, scale=10, size=3).round(1))

a = np.random.default_rng(7).integers(0, 100, 5)
b = np.random.default_rng(7).integers(0, 100, 5)
c = np.random.default_rng(8).integers(0, 100, 5)
print(a, b, c, sep="\n")

especes = ["sardinelle", "thiof", "dorade", "poulpe"]
tirage = rng.choice(especes, size=10, p=[0.5, 0.2, 0.2, 0.1])
print(tirage)
valeurs, effectifs = np.unique(tirage, return_counts=True)
print({str(v): int(e) for v, e in zip(valeurs, effectifs)})

print(rng.choice(np.arange(1, 41), size=3, replace=False))

df = pd.DataFrame({
    "pirogue": ["NG-01", "NG-02", "NG-03", "NG-04", "NG-05"],
    "engin":   ["filet", "ligne", "filet", "casier", "ligne"],
    "prise_kg": [520.0, 48.5, 610.2, 31.0, 55.3],
})
print(df)
print(df.dtypes)

print(df["prise_kg"].mean())                 # une colonne
print(df[df["engin"] == "ligne"])           # un filtre
df["prise_t"] = df["prise_kg"] / 1000        # nouvelle colonne
print(df.loc[df["prise_kg"] > 100, ["pirogue", "prise_t"]])

print(df.groupby("engin")["prise_kg"].agg(["count", "mean", "max"]))

x = rng.normal(50, 10, size=1000)
grille = np.linspace(10, 90, 200)

fig, ax = plt.subplots()
ax.hist(x, bins=30, density=True, alpha=0.5, label="1 000 tirages")
ax.plot(grille, stats.norm.pdf(grille, 50, 10), label="densité N(50, 10)")
ax.set_xlabel("valeur")
ax.set_ylabel("densité")
ax.legend()

loi = stats.norm(loc=50, scale=10)       # loi « gelée »
print("P(X <= 60)    :", round(loi.cdf(60), 4))
print("quantile 97,5 %:", round(loi.ppf(0.975), 2))
print("intervalle 95 %:", np.round(loi.interval(0.95), 2))
print("3 tirages     :", loi.rvs(size=3, random_state=rng).round(1))

from donnees_ngor import debarquements

deb = debarquements()
print(deb.shape)
print(deb.columns.tolist())
print(deb[["date", "mer", "pirogue", "engin", "espece",
           "prise_kg", "prix_kg"]].head())

vue = deb[["prise_kg", "prix_kg"]].copy()
vue["valeur_kfcfa"] = deb["valeur_fcfa"] / 1000
print(vue.describe().round(0))

resume = deb.groupby("engin").agg(
    sorties=("prise_kg", "size"),
    prise_moy=("prise_kg", "mean"),
    valeur_moy=("valeur_fcfa", "mean"),
)
print(resume.round(0))

mensuel = deb.groupby("mois")["prise_kg"].sum() / 1000   # tonnes
fig, ax = plt.subplots(figsize=(6, 3))
couleurs = ["#257de0" if m in (12, 1, 2, 3, 4, 5) else "#f47230"
            for m in mensuel.index]
ax.bar(mensuel.index, mensuel.values, color=couleurs, width=0.7)
ax.set_xticks(range(1, 13))
ax.set_xlabel("mois")
ax.set_ylabel("tonnes débarquées")
ax.set_title("Bleu : saison froide — orange : saison chaude", loc="left")
