"""Chapitre 6 - Échantillonnage et estimation
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats, optimize
from donnees_ngor import debarquements

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)
deb = debarquements()

population = deb.loc[deb["engin"] == "ligne", "prise_kg"].to_numpy()
mu = population.mean()
print(f"taille de la population : {population.size}")
print(f"vraie moyenne mu        : {mu:.2f} kg")

echantillon = rng.choice(population, size=30, replace=False)
print(f"estimation sur 30 sorties : {echantillon.mean():.2f} kg")

sigma2 = population.var()                 # variance de la population
n, R = 5, 200_000
ech = rng.choice(population, size=(R, n))   # tirages avec remise
v_n = ech.var(axis=1, ddof=0)
v_n1 = ech.var(axis=1, ddof=1)
print(f"vraie variance        : {sigma2:8.1f}")
for nom, v in [("S_n^2 (division par n)  ", v_n),
               ("S^2   (division par n-1)", v_n1)]:
    print(f"moyenne de {nom}: {v.mean():8.1f}"
          f"  (biais {v.mean() / sigma2 - 1:+.1%})")
print(f"EQM S_n^2 : {np.mean((v_n - sigma2)**2):.3e}")
print(f"EQM S^2   : {np.mean((v_n1 - sigma2)**2):.3e}")

def compare(tirer, centre, n=30, R=50_000):
    x = tirer((R, n))
    m, med = x.mean(axis=1), np.median(x, axis=1)
    return np.sqrt(np.mean((m - centre)**2)), \
           np.sqrt(np.mean((med - centre)**2))

lois = {
    "normale":       lambda s: rng.normal(0, 1, s),
    "Student t(3)":  lambda s: rng.standard_t(3, s),
    "Laplace":       lambda s: rng.laplace(0, 1, s),
    "normale + 5 % d'aberrants":
        lambda s: np.where(rng.random(s) < 0.05, rng.normal(0, 10, s),
                           rng.normal(0, 1, s)),
}
print(f"{'loi':28s} {'REQM moyenne':>13s} {'REQM médiane':>13s}")
for nom, tirer in lois.items():
    a, b = compare(tirer, 0.0)
    print(f"{nom:28s} {a:13.3f} {b:13.3f}")

comptes = np.array([2, 4, 3, 1, 5, 3, 2, 4, 6, 3, 2, 3, 4, 1, 3, 5])
lam = np.linspace(1.5, 5, 300)
loglik = [stats.poisson(l).logpmf(comptes).sum() for l in lam]

res = optimize.minimize_scalar(
    lambda l: -stats.poisson(l).logpmf(comptes).sum(),
    bounds=(0.1, 10), method="bounded")
print(f"moyenne empirique : {comptes.mean():.4f}")
print(f"EMV numérique     : {res.x:.4f}")

fig, ax = plt.subplots(figsize=(6, 2.7))
ax.plot(lam, loglik)
ax.axvline(res.x, color="#f47230", lw=1, ls="--")
ax.set_xlabel("lambda")
ax.set_ylabel("log-vraisemblance")

x = deb.loc[deb["engin"] == "casier", "prise_kg"].to_numpy()

def moins_loglik(params):
    log_k, log_theta = params          # on optimise les logarithmes
    return -stats.gamma(a=np.exp(log_k), scale=np.exp(log_theta)) \
        .logpdf(x).sum()

res = optimize.minimize(moins_loglik, x0=[0.0, np.log(x.mean())],
                        method="Nelder-Mead")
k_hat, theta_hat = np.exp(res.x)
print(f"optimisation : k = {k_hat:.3f}, theta = {theta_hat:.3f}")
a, loc, scale = stats.gamma.fit(x, floc=0)
print(f"stats.fit    : k = {a:.3f}, theta = {scale:.3f}")
print(f"log-vraisemblance gamma      : {-res.fun:.1f}")
s, _, sc = stats.lognorm.fit(x, floc=0)
print(f"log-vraisemblance log-normale: "
      f"{stats.lognorm(s, scale=sc).logpdf(x).sum():.1f}")

fig, ax = plt.subplots(figsize=(6, 3.6))
manques = 0
for k in range(50):
    e = rng.choice(population, size=30, replace=False)
    m, es = e.mean(), e.std(ddof=1) / np.sqrt(30)
    t = stats.t.ppf(0.975, df=29)
    bas, haut = m - t * es, m + t * es
    ok = bas <= mu <= haut
    manques += not ok
    ax.plot([bas, haut], [k, k], color="#257de0" if ok else "#f47230",
            lw=1.6)
    ax.plot(m, k, "o", ms=2.5, color="#333333")
ax.axvline(mu, color="#333333", lw=0.8)
ax.set_yticks([])
ax.set_xlabel("prise moyenne (kg)")
print(f"intervalles qui manquent mu : {manques} sur 50")

for n in [5, 10, 30, 100]:
    print(f"n = {n:3d} : t = {stats.t.ppf(0.975, n - 1):.3f}")
print(f"normale : z = {stats.norm.ppf(0.975):.3f}")

e = rng.choice(population, size=30, replace=False)
ic = stats.t.interval(0.95, df=29, loc=e.mean(),
                      scale=stats.sem(e))
print(f"IC 95 % : [{ic[0]:.2f} ; {ic[1]:.2f}] kg   (mu = {mu:.2f})")

def wald(k, n, z=1.96):
    p = k / n
    m = z * np.sqrt(p * (1 - p) / n)
    return p - m, p + m

def wilson(k, n, z=1.96):
    p = k / n
    centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    m = z / (1 + z**2 / n) * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    return centre - m, centre + m

def couverture(methode, p, n, R=100_000):
    k = rng.binomial(n, p, size=R)
    bas, haut = methode(k, n)
    return np.mean((bas <= p) & (p <= haut))

print(f"{'p':>5s} {'n':>5s} {'Wald':>7s} {'Wilson':>7s}")
for p, n in [(0.5, 30), (0.1, 30), (0.05, 30), (0.05, 100), (0.05, 500)]:
    print(f"{p:5.2f} {n:5d} {couverture(wald, p, n):7.3f}"
          f" {couverture(wilson, p, n):7.3f}")

from statsmodels.stats.proportion import proportion_confint

grosses = (e > 100).sum()
for methode in ["normal", "wilson"]:
    bas, haut = proportion_confint(grosses, 30, method=methode)
    print(f"{methode:7s}: [{bas:.3f} ; {haut:.3f}]")
print(f"vraie proportion : {(population > 100).mean():.3f}")

y = np.log(e)
n, s2 = y.size, y.var(ddof=1)
bas = (n - 1) * s2 / stats.chi2.ppf(0.975, n - 1)
haut = (n - 1) * s2 / stats.chi2.ppf(0.025, n - 1)
print(f"sigma estimé (log) : {np.sqrt(s2):.3f}")
print(f"IC 95 % de sigma   : [{np.sqrt(bas):.3f} ; {np.sqrt(haut):.3f}]"
      "   (vrai : 0.55)")

sigma = population.std(ddof=1)
for E in [10, 5, 2]:
    n = int(np.ceil((1.96 * sigma / E) ** 2))
    print(f"marge {E:2d} kg -> n = {n}")
