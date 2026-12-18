"""Chapitre 5 - Lois des grands nombres et théorème central limite
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

rng = np.random.default_rng(2026)
# Modèle de prise à la ligne (saison chaude) du chapitre 4
prise = stats.lognorm(s=0.55, scale=40)
mu, sigma = prise.mean(), prise.std()
print(f"espérance mu = {mu:.2f} kg, écart-type sigma = {sigma:.2f} kg")

for n in [1, 10, 100, 1000]:
    moyennes = prise.rvs(size=(20_000, n), random_state=rng).mean(axis=1)
    print(f"n = {n:4d} : moyenne {moyennes.mean():6.2f}"
          f" | écart-type {moyennes.std():6.3f}"
          f" | sigma/sqrt(n) {sigma / np.sqrt(n):6.3f}")

n = 5000
idx = np.arange(1, n + 1)
fig, ax = plt.subplots(figsize=(6, 3))
for k in range(5):
    x = prise.rvs(n, random_state=rng)
    ax.plot(idx, np.cumsum(x) / idx, lw=1)
for signe in [-1, 1]:
    ax.plot(idx, mu + signe * 2 * sigma / np.sqrt(idx), color="#333333",
            lw=0.8, ls="--")
ax.axhline(mu, color="#333333", lw=0.8)
ax.set_xscale("log")
ax.set_ylim(25, 75)
ax.set_xlabel("nombre de sorties n (échelle log)")
ax.set_ylabel("moyenne des prises (kg)")

fig, axes = plt.subplots(2, 2, figsize=(6.2, 4.4))
for ax, n in zip(axes.flat, [1, 5, 30, 200]):
    m = prise.rvs(size=(50_000, n), random_state=rng).mean(axis=1)
    ax.hist(m, bins=80, density=True, color="#257de0", alpha=0.75)
    g = np.linspace(m.min(), np.quantile(m, 0.999), 300)
    ax.plot(g, stats.norm.pdf(g, mu, sigma / np.sqrt(n)),
            color="#f47230", lw=1.6)
    ax.set_title(f"n = {n}   (asymétrie {stats.skew(m):.2f})",
                 loc="left", fontsize=9)
    ax.set_yticks([])
fig.tight_layout()

m_sortie, s_sortie = 151_000, 112_000           # FCFA (chapitre 4)
m_an, s_an = 200 * m_sortie, np.sqrt(200) * s_sortie
an = stats.norm(m_an, s_an)
print(f"revenu annuel : {m_an / 1e6:.1f} M ± {s_an / 1e6:.2f} M FCFA")
print(f"CV sortie {s_sortie / m_sortie:.2f} -> CV année {s_an / m_an:.3f}")
print(f"P(revenu annuel < 28 M FCFA) = {an.cdf(28e6):.3f}")

n, p = 300, 0.85
exact = stats.binom(n, p).cdf(245)
m, s = n * p, np.sqrt(n * p * (1 - p))
sans = stats.norm.cdf((245 - m) / s)
avec = stats.norm.cdf((245 + 0.5 - m) / s)
print(f"exact {exact:.4f} | normale {sans:.4f}"
      f" | normale corrigée {avec:.4f}")

n = 100_000
idx = np.arange(1, n + 1)
lois = {
    "log-normale": (prise.rvs(n, random_state=rng), mu),
    "Pareto(1,5)": (stats.pareto(1.5).rvs(n, random_state=rng), 3.0),
    "Cauchy": (stats.cauchy().rvs(n, random_state=rng), 0.0),
}
fig, axes = plt.subplots(3, 1, figsize=(6, 4.6), sharex=True)
for ax, (nom, (x, esp)) in zip(axes, lois.items()):
    ax.plot(idx, np.cumsum(x) / idx - esp, lw=1)
    ax.axhline(0, color="#333333", lw=0.8)
    ax.set_title(nom, loc="left", fontsize=9)
axes[-1].set_xscale("log")
axes[-1].set_xlabel("n (échelle log)")
fig.tight_layout()

def ecart_type_moyenne(n, part_commune, rng, n_sim=20_000):
    """Écart-type de la moyenne de n log-prises (variance totale 0,55²)
    lorsqu'une part de la variance provient d'un choc commun."""
    v = 0.55**2
    commun = rng.normal(0, np.sqrt(part_commune * v), size=(n_sim, 1))
    indiv = rng.normal(0, np.sqrt((1 - part_commune) * v),
                       size=(n_sim, n))
    x = 40 * np.exp(commun + indiv)
    return x.mean(axis=1).std()

for part in [0.0, 0.2, 0.5]:
    e = [ecart_type_moyenne(n, part, rng) for n in [1, 10, 40, 400]]
    print(f"part commune {part:.0%} : "
          + "  ".join(f"{v:5.1f}" for v in e))
print("(colonnes : n = 1, 10, 40, 400 pirogues)")

def monte_carlo(g, tirer, N, rng):
    """Estimation de E[g(Y)] avec intervalle de confiance à 95 %."""
    v = g(tirer(N, rng))
    est, es = v.mean(), v.std(ddof=1) / np.sqrt(N)
    return est, est - 1.96 * es, est + 1.96 * es

# Probabilité qu'une sortie dépasse 100 kg
est, bas, haut = monte_carlo(lambda y: (y > 100).astype(float),
                             lambda N, r: prise.rvs(N, random_state=r),
                             100_000, rng)
print(f"P(prise > 100) ≈ {est:.4f}  IC95 [{bas:.4f} ; {haut:.4f}]")
print(f"valeur exacte  = {prise.sf(100):.4f}")

def couverture(n, n_rep, rng):
    x = prise.rvs(size=(n_rep, n), random_state=rng)
    m = x.mean(axis=1)
    es = x.std(axis=1, ddof=1) / np.sqrt(n)
    return np.mean((m - 1.96 * es <= mu) & (mu <= m + 1.96 * es))

for n in [5, 10, 30, 100, 1000]:
    print(f"n = {n:4d} : couverture réelle {couverture(n, 20_000, rng):.3f}")
