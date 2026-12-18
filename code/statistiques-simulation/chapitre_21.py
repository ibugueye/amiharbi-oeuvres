"""Chapitre 21 - Méthodologie d'une étude de simulation
Statistiques et simulation avec Python - Amiharbi Gueye"""

import heapq
import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from scipy.stats import qmc
import statsmodels.formula.api as smf

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

def quai(equipes, n_moyen, med_filet, rng, med_autre=10.0, sigma=0.4):
    """Une matinée : attente moyenne (min) au quai, ordre d'arrivée."""
    n = rng.poisson(n_moyen)
    # heures de retour : densité (h-8)^2 (14-h), simulée par une loi beta
    arrivee = np.sort(60 * 6 * rng.beta(3, 2, n))
    filet = rng.random(n) < 0.35
    duree = np.where(filet, med_filet, med_autre) * \
        np.exp(rng.normal(0, sigma, n))
    libre = [0.0] * equipes             # instants de libération des équipes
    attente = np.empty(n)
    for i in range(n):
        t_libre = heapq.heappop(libre)
        debut = max(arrivee[i], t_libre)
        attente[i] = debut - arrivee[i]
        heapq.heappush(libre, debut + duree[i])
    return attente.mean() if n > 0 else 0.0

print(f"une matinée, 2 équipes : {quai(2, 40, 25, rng):.1f} min")

def file_mmc(lam, mu, c, n, rng):
    """Attente moyenne simulée d'une file M/M/c en régime stationnaire."""
    arr = np.cumsum(rng.exponential(1 / lam, n))
    dur = rng.exponential(1 / mu, n)
    libre = [0.0] * c
    att = np.empty(n)
    for i in range(n):
        t = heapq.heappop(libre)
        d = max(arr[i], t)
        att[i] = d - arr[i]
        heapq.heappush(libre, d + dur[i])
    return att[n // 10:].mean()           # on écarte le début

def erlang_c_wq(lam, mu, c):
    """Attente moyenne théorique d'une file M/M/c (formule d'Erlang C)."""
    a, rho = lam / mu, lam / (c * mu)
    s = sum(a**k / math.factorial(k) for k in range(c))
    pc = a**c / math.factorial(c) / (1 - rho)
    p_attente = pc / (s + pc)
    return p_attente / (c * mu - lam)

assert quai(100, 40, 25, rng) == 0.0, "avec 100 équipes, aucune attente"
for c, lam in [(1, 0.8), (2, 1.6), (3, 2.5)]:
    sim = file_mmc(lam, 1.0, c, 400_000, rng)
    print(f"M/M/{c}, rho = {lam / c:.2f} : simulé {sim:.3f}"
          f" | Erlang C {erlang_c_wq(lam, 1.0, c):.3f}")

def attentes_mm1(n, rho, rng):
    a = rng.exponential(1 / rho, n)          # inter-arrivées (mu = 1)
    s = rng.exponential(1.0, n)
    w = np.zeros(n)
    for i in range(1, n):                    # récurrence de Lindley
        w[i] = max(0.0, w[i - 1] + s[i - 1] - a[i])
    return w

n, rho = 2000, 0.9
moy = np.mean([attentes_mm1(n, rho, rng) for _ in range(500)], axis=0)
lisse = pd.Series(moy).rolling(50, center=True, min_periods=1).mean()
fig, ax = plt.subplots(figsize=(6, 2.8))
ax.plot(moy, color="#bdbdbd", lw=0.6)
ax.plot(lisse, color="#257de0")
ax.axhline(rho / (1 - rho), color="#333333", ls="--", lw=0.8)
ax.set_xlabel("numéro du client")
ax.set_ylabel("attente moyenne")
print(f"clients 1 à 200 : {moy[:200].mean():.2f}"
      f" | clients 1000 à 2000 : {moy[1000:].mean():.2f}"
      f" | théorie : {rho / (1 - rho):.2f}")

def repetitions_necessaires(f, precision_rel, rng, R0=30, R_max=5000):
    v = [f(rng) for _ in range(R0)]
    while True:
        m, s = np.mean(v), np.std(v, ddof=1)
        demi = stats.t.ppf(0.975, len(v) - 1) * s / np.sqrt(len(v))
        if demi <= precision_rel * m or len(v) >= R_max:
            return len(v), m, demi
        besoin = int(np.ceil((stats.t.ppf(0.975, len(v) - 1) * s
                              / (precision_rel * m)) ** 2))
        v += [f(rng) for _ in range(min(besoin, R_max) - len(v))]

for c in [2, 3]:
    R, m, d = repetitions_necessaires(lambda g: quai(c, 40, 25, g), 0.05,
                                      rng)
    print(f"{c} équipes : {R} répétitions pour ± 5 % ->"
          f" {m:.1f} ± {d:.1f} min")

R = 200
indep = np.array([quai(2, 40, 25, rng) - quai(3, 40, 25, rng)
                  for _ in range(R)])
crn = np.array([quai(2, 40, 25, np.random.default_rng(r))
                - quai(3, 40, 25, np.random.default_rng(r))
                for r in range(R)])
for nom, d in [("indépendants", indep), ("communs", crn)]:
    print(f"tirages {nom:12s}: différence {d.mean():5.1f} min,"
          f" écart-type {d.std(ddof=1):5.1f}")
print(f"gain : {indep.var(ddof=1) / crn.var(ddof=1):.1f} fois moins de"
      " répétitions")

niveaux = {"equipes": (2, 3), "flux": (35, 45), "filet": (20, 30)}
lignes = []
for e in (-1, 1):
    for f in (-1, 1):
        for d in (-1, 1):
            for r in range(40):
                g = np.random.default_rng(1000 + r)       # CRN
                a = quai(niveaux["equipes"][e > 0], niveaux["flux"][f > 0],
                         niveaux["filet"][d > 0], g)
                lignes.append({"E": e, "F": f, "D": d, "attente": a})
plan = pd.DataFrame(lignes)
mod = smf.ols("np.log(attente + 1) ~ E * F * D", data=plan).fit()
effets = pd.DataFrame({"effet": mod.params, "es": mod.bse}).round(3)
print(effets)
print(plan.groupby(["E", "F", "D"])["attente"].mean().round(1)
      .unstack("D"))

ref = {"n_moyen": 40, "med_filet": 25.0, "med_autre": 10.0, "sigma": 0.4}

def attente_moy(params, R=150):
    return np.mean([quai(2, params["n_moyen"], params["med_filet"],
                         np.random.default_rng(5000 + r),
                         med_autre=params["med_autre"],
                         sigma=params["sigma"]) for r in range(R)])

base = attente_moy(ref)
tornade = []
for nom in ref:
    bas = attente_moy({**ref, nom: ref[nom] * 0.8})
    haut = attente_moy({**ref, nom: ref[nom] * 1.2})
    tornade.append((nom, bas - base, haut - base))
tornade.sort(key=lambda t: abs(t[2] - t[1]))
print(f"attente de référence : {base:.1f} min")
for nom, b, h in tornade[::-1]:
    print(f"{nom:10s} -20 % : {b:+5.1f} min | +20 % : {h:+5.1f} min")
fig, ax = plt.subplots(figsize=(6, 2.4))
for i, (nom, b, h) in enumerate(tornade):
    ax.barh(i, h, color="#f47230", height=0.5)
    ax.barh(i, b, color="#257de0", height=0.5)
ax.set_yticks(range(len(tornade)), [t[0] for t in tornade])
ax.axvline(0, color="#333333", lw=0.8)
ax.set_xlabel("écart d'attente (min) : -20 % (bleu), +20 % (orange)")

plan_lh = qmc.LatinHypercube(d=4, seed=rng).random(200)
bornes_bas = np.array([32, 20.0, 8.0, 0.3])
bornes_haut = np.array([48, 30.0, 12.0, 0.5])
X = qmc.scale(plan_lh, bornes_bas, bornes_haut)
y = np.array([attente_moy(dict(zip(ref, x)), R=40) for x in X])
Xs = (X - X.mean(axis=0)) / X.std(axis=0)
ys = (y - y.mean()) / y.std()
coef, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(ys)), Xs]), ys,
                           rcond=None)
r2 = 1 - np.sum((ys - np.column_stack([np.ones(len(ys)), Xs]) @ coef)**2) \
    / np.sum(ys**2)
for nom, c in zip(ref, coef[1:]):
    print(f"{nom:10s} coefficient standardisé {c:+.3f}")
print(f"R2 de la régression : {r2:.3f}")
