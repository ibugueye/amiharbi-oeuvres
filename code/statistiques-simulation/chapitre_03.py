"""Chapitre 3 - Probabilités : le langage de l'incertitude
Statistiques et simulation avec Python - Amiharbi Gueye"""

import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from donnees_ngor import debarquements

rng = np.random.default_rng(2026)

omega = {1, 2, 3, 4, 5, 6}
A = {2, 4, 6}          # nombre pair
B = {4, 5, 6}          # au moins 4
print("non A  :", omega - A)
print("A ou B :", A | B)
print("A et B :", A & B)

n = 5000
fig, ax = plt.subplots(figsize=(6, 2.9))
for graine in [1, 2, 3]:
    des = np.random.default_rng(graine).integers(1, 7, size=n)
    freq = np.cumsum(des == 6) / np.arange(1, n + 1)
    ax.plot(np.arange(1, n + 1), freq, lw=1.2, label=f"graine {graine}")
ax.axhline(1 / 6, color="#333333", lw=0.8, ls="--")
ax.set_xscale("log")
ax.set_xlabel("nombre de lancers (échelle log)")
ax.set_ylabel("fréquence de 6")
ax.legend()

print("C(40, 3) =", math.comb(40, 3))    # 3 pirogues parmi 40
print("A(40, 3) =", math.perm(40, 3))    # avec ordre de passage

exact = 1 - math.comb(35, 3) / math.comb(40, 3)
print(f"Probabilité exacte : {exact:.4f}")

# Vérification par simulation : pirogues 0 à 4 en infraction
n_sim = 100_000
detecte = 0
for _ in range(n_sim):
    controle = rng.choice(40, size=3, replace=False)
    detecte += (controle < 5).any()
print(f"Estimation simulée : {detecte / n_sim:.4f}")

deb = debarquements()
jours = deb.groupby("date").agg(mer=("mer", "first"),
                                sorties=("pirogue", "size"))
jours["vendredi"] = jours.index.dayofweek == 4
jours["p_sortie"] = jours["sorties"] / 40
tab = jours.groupby(["mer", "vendredi"])["p_sortie"].agg(["size", "mean"])
print(tab.round(3))

p_s = 0.85 * 0.88 + 0.25 * 0.12
froide = jours[(jours.index.month.isin([12, 1, 2, 3, 4, 5]))
               & ~jours["vendredi"]]
print(f"théorique : {p_s:.3f}  | observé : {froide['p_sortie'].mean():.3f}")

n = 200_000
agitee = rng.random(n) < 0.12
p = np.where(agitee, 0.25, 0.85)
sort_a = rng.random(n) < p          # pirogue A
sort_b = rng.random(n) < p          # pirogue B, même mer
pa, pb = sort_a.mean(), sort_b.mean()
pab = (sort_a & sort_b).mean()
print(f"P(A) P(B)  = {pa * pb:.4f}")
print(f"P(A et B)  = {pab:.4f}")
print(f"P(B | A)   = {pab / pa:.4f}  contre P(B) = {pb:.4f}")

p_g = 0.12             # a priori : mer agitée
sens = 0.90            # P(alerte | agitée)
fausse = 0.15          # P(alerte | calme)

p_alerte = sens * p_g + fausse * (1 - p_g)
post = sens * p_g / p_alerte
print(f"P(alerte)          = {p_alerte:.3f}")
print(f"P(agitée | alerte) = {post:.3f}")

n = 10_000
agitee = rng.random(n) < p_g
alerte = np.where(agitee, rng.random(n) < sens, rng.random(n) < fausse)
print(pd.crosstab(alerte, agitee,
                  rownames=["alerte"], colnames=["agitée"]))
print(f"fréquence d'agitation parmi les alertes : "
      f"{agitee[alerte].mean():.3f}")

fausses = np.linspace(0.005, 0.30, 200)
fig, ax = plt.subplots(figsize=(6, 2.9))
for prior in [0.05, 0.12, 0.30]:
    post = sens * prior / (sens * prior + fausses * (1 - prior))
    ax.plot(fausses, post, label=f"a priori {prior:.0%}")
ax.set_xlabel("taux de fausses alertes")
ax.set_ylabel("P(agitée | alerte)")
ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
ax.legend()

def p_coincidence(n):
    return 1 - np.prod((365 - np.arange(n)) / 365)

def p_coincidence_sim(n, n_sim, rng):
    dates = rng.integers(0, 365, size=(n_sim, n))
    dates.sort(axis=1)
    return (np.diff(dates, axis=1) == 0).any(axis=1).mean()

for n in [10, 23, 30, 50]:
    print(f"n = {n:2d} : exact {p_coincidence(n):.3f}"
          f" | simulé {p_coincidence_sim(n, 50_000, rng):.3f}")

def estime(p_vrai, N, rng):
    p_hat = (rng.random(N) < p_vrai).mean()
    marge = 1.96 * np.sqrt(p_hat * (1 - p_hat) / N)
    return p_hat, marge

for N in [100, 10_000, 1_000_000]:
    p_hat, m = estime(exact, N, rng)
    print(f"N = {N:>9,} : {p_hat:.4f} ± {m:.4f}")
print(f"valeur exacte  : {exact:.4f}")
