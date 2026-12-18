"""Chapitre 4 - Variables aléatoires et lois usuelles
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from donnees_ngor import debarquements

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)
deb = debarquements()

n = 1_000_000
X = rng.integers(1, 7, n)
Y = rng.integers(1, 7, n)
print(f"E[X+Y]   simulé {np.mean(X + Y):.4f} | théorique {7:.4f}")
print(f"Var(X+Y) simulé {np.var(X + Y):.4f} | théorique {35/6:.4f}")
print(f"Var(2X)  simulé {np.var(2 * X):.4f} | théorique {4*35/12:.4f}")
print(f"Var(X+X) simulé {np.var(X + X):.4f}  (X et X ne sont pas"
      " indépendantes !)")

jours = deb.groupby("date").agg(mer=("mer", "first"),
                                sorties=("pirogue", "size"))
calmes = jours[(jours["mer"] == "calme")
               & (jours.index.dayofweek != 4)]["sorties"]
loi = stats.binom(40, 0.85)
k = np.arange(22, 41)
obs = calmes.value_counts(normalize=True).reindex(k, fill_value=0)

fig, ax = plt.subplots(figsize=(6, 2.8))
ax.bar(k, obs.values, width=0.7, color="#257de0", label="observé")
ax.plot(k, loi.pmf(k), "o", color="#f47230", ms=5, label="B(40 ; 0,85)")
ax.set_xlabel("nombre de pirogues sorties")
ax.set_ylabel("probabilité")
ax.legend()
print(f"moyenne observée {calmes.mean():.2f} | théorique {loi.mean():.2f}")
print(f"variance observée {calmes.var():.2f} | théorique {loi.var():.2f}")
print(f"P(au moins 38 sorties) = {loi.sf(37):.4f}")

g = stats.geom(0.12)
print(f"E[T] = {g.mean():.2f} jours")
print(f"P(T > 14) = {g.sf(14):.3f}  (deux semaines sans houle)")
print(f"médiane   = {g.median():.0f} jours")

arr = stats.poisson(3)
for k in range(9):
    print(f"P(X = {k}) = {arr.pmf(k):.4f}")
print(f"P(X > 4) = {arr.sf(4):.4f}  -> débordement")

b, p = stats.binom(400, 1 / 200), stats.poisson(2)
for k in range(6):
    print(f"k={k}  binomiale {b.pmf(k):.4f}   Poisson {p.pmf(k):.4f}")

h = stats.hypergeom(M=40, n=5, N=3)
print("P(0), P(1), P(2), P(3) :", h.pmf(range(4)).round(4))
print(f"P(au moins une) = {h.sf(0):.4f}")

durees = rng.exponential(scale=5.0, size=200_000)     # minutes
instants = np.cumsum(durees)
tranche = (instants // 15).astype(int)
comptes = np.bincount(tranche)[:-1]       # dernière tranche incomplète

k = np.arange(0, 12)
freq = np.bincount(comptes, minlength=12)[:12] / comptes.size
fig, ax = plt.subplots(figsize=(6, 2.6))
ax.bar(k, freq, width=0.7, color="#257de0", label="simulation")
ax.plot(k, stats.poisson(3).pmf(k), "o", color="#f47230", ms=5,
        label="Poisson(3)")
ax.set_xlabel("arrivées par quart d'heure")
ax.legend()
print(f"moyenne {comptes.mean():.3f}, variance {comptes.var():.3f}")

z = stats.norm()
for k in [1, 2, 3]:
    print(f"P(|Z| < {k}) = {z.cdf(k) - z.cdf(-k):.4f}")
print(f"quantile 0,975 de N(0,1) : {z.ppf(0.975):.4f}")

L = stats.norm(loc=55, scale=9)
print(f"P(L < 32 cm)    = {L.cdf(32):.4f}")
print(f"P(45 < L < 65)  = {L.cdf(65) - L.cdf(45):.4f}")
print(f"décile inférieur: {L.ppf(0.10):.1f} cm")

x = deb.query("engin == 'ligne' and saison == 'chaude'")["prise_kg"]
s, loc, scale = stats.lognorm.fit(x, floc=0)
print(f"sigma estimé   : {s:.3f}   (vrai : 0.55)")
print(f"médiane estimée: {scale:.1f} kg (vraie : 40)")
ajust = stats.lognorm(s, scale=scale)
print(f"espérance du modèle : {ajust.mean():.1f} kg"
      f" | moyenne observée : {x.mean():.1f} kg")

q = np.linspace(0.005, 0.995, 199)
obs = np.quantile(x, q)
normale = stats.norm(x.mean(), x.std())

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.9))
for ax, modele, titre in [(axes[0], normale, "loi normale"),
                          (axes[1], ajust, "loi log-normale")]:
    th = modele.ppf(q)
    ax.plot(th, obs, ".", ms=4)
    lim = [min(th.min(), obs.min()), max(th.max(), obs.max())]
    ax.plot(lim, lim, color="#333333", lw=0.8)
    ax.set_title(titre, loc="left")
    ax.set_xlabel("quantiles théoriques (kg)")
axes[0].set_ylabel("quantiles observés (kg)")

attente = rng.exponential(5, size=(100_000, 3)).sum(axis=1)
G = stats.gamma(a=3, scale=5)
print(f"P(3 arrivées en moins de 10 min) simulé {np.mean(attente < 10):.4f}"
      f" | gamma {G.cdf(10):.4f}")

n = 200_000
prise = stats.lognorm(0.55, scale=40).rvs(n, random_state=rng)
espece = rng.choice(3, size=n, p=[0.40, 0.35, 0.25])
prix_moy = np.array([4500, 2500, 3500])[espece]
prix = prix_moy * np.exp(rng.normal(0, 0.12, n))
carbu = rng.normal(15_000, 3_000, n)
net = prise * prix - carbu

print(f"revenu net moyen  : {net.mean():9,.0f} FCFA")
print(f"revenu net médian : {np.median(net):9,.0f} FCFA")
print(f"écart-type        : {net.std():9,.0f} FCFA")
print(f"P(perte)          : {np.mean(net < 0):.4f}")
print("déciles (milliers FCFA) :",
      np.round(np.quantile(net, np.arange(0.1, 1, 0.1)) / 1000))

fig, ax = plt.subplots(figsize=(6, 2.6))
ax.hist(net / 1000, bins=200, range=(-50, 800), color="#00b894")
ax.axvline(0, color="#333333", lw=0.8)
ax.set_xlabel("revenu net (milliers de FCFA)")
ax.set_ylabel("effectif")
