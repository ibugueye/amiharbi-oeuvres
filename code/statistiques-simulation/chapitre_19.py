"""Chapitre 19 - Simulation des risques financiers
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
import statsmodels.formula.api as smf
from donnees_modeles import microcredits

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

poids = np.array([0.40, 0.30, 0.30])
mu_j = np.array([0.0004, 0.0003, 0.0002])       # rendements moyens/jour
vol_j = np.array([0.015, 0.018, 0.004])         # volatilités/jour
corr = np.array([[1.0, 0.5, 0.1],
                 [0.5, 1.0, 0.2],
                 [0.1, 0.2, 1.0]])
cov = np.outer(vol_j, vol_j) * corr
L = np.linalg.cholesky(cov)
nu, valeur = 4, 100.0                           # millions de FCFA

def rendements_student(n_sim, n_jours, rng):
    """Rendements journaliers de Student multivariés (n_sim, n_jours, 3)."""
    z = rng.standard_normal((n_sim, n_jours, 3)) @ L.T
    w = np.sqrt(rng.chisquare(nu, (n_sim, n_jours, 1)) / nu)
    return mu_j + z / w * np.sqrt((nu - 2) / nu)   # variance préservée

def rendements_normaux(n_sim, n_jours, rng):
    return mu_j + rng.standard_normal((n_sim, n_jours, 3)) @ L.T

N = 100_000
pertes = {}
for nom, f in [("normale", rendements_normaux),
               ("Student", rendements_student)]:
    r = f(N, 10, rng)
    facteur = np.prod(1 + r, axis=1)            # croissance sur 10 jours
    pertes[nom] = valeur * (1 - facteur @ poids)

for nom, l in pertes.items():
    var99 = np.quantile(l, 0.99)
    cvar99 = l[l >= var99].mean()
    var999 = np.quantile(l, 0.999)
    print(f"{nom:8s}: VaR 99 % {var99:5.2f} M | CVaR 99 % {cvar99:5.2f} M"
          f" | VaR 99,9 % {var999:5.2f} M")

fig, ax = plt.subplots(figsize=(6, 2.8))
for (nom, l), c in zip(pertes.items(), ["#257de0", "#f47230"]):
    xs = np.sort(l)
    queue = 1 - np.arange(1, xs.size + 1) / xs.size
    ax.plot(xs, queue, color=c, label=nom)
ax.set_yscale("log")
ax.set_xlim(0, None)
ax.set_ylim(1e-5, 0.5)
ax.set_xlabel("perte sur 10 jours (M FCFA)")
ax.set_ylabel("P(perte > x)")
ax.legend()

cotis, n_membres, r = 50_000, 12, 0.015
actu = (1 + r) ** -np.arange(n_membres)
van = 600_000 * actu - cotis * actu.sum()
for k in [1, 4, 8, 12]:
    print(f"rang {k:2d} : VAN {van[k - 1]:+9,.0f} FCFA")

def tontine(p_defaut, rng, n_sim=50_000):
    """Gain net (non actualisé) de chaque rang, sur n_sim tontines."""
    gains = np.zeros((n_sim, n_membres))
    for s in range(n_sim):
        actif = np.ones(n_membres, dtype=bool)
        for t in range(n_membres):
            # défaillances parmi ceux qui ont déjà touché leur lot (rangs < t)
            if t > 0:
                touche = np.arange(n_membres) < t
                part = touche & actif & (rng.random(n_membres) < p_defaut)
                actif &= ~part
            payeurs = actif.copy()
            gains[s, payeurs] -= cotis
            gains[s, t] += cotis * payeurs.sum()
    return gains

g = tontine(0.03, rng, n_sim=20_000)
recap = pd.DataFrame({
    "gain moyen": g.mean(axis=0).round(-2),
    "P(perte)": (g < 0).mean(axis=0).round(3),
    "perte au pire 5 %": np.quantile(g, 0.05, axis=0).round(-3),
}, index=pd.Index(range(1, 13), name="rang"))
print(recap.iloc[[0, 3, 7, 9, 10, 11]])

def journee(liquide0, total, rng, n_moy=80, p_retrait=0.55):
    liquide, elec = liquide0, total - liquide0
    refus = 0
    n = rng.poisson(n_moy)
    retrait = rng.random(n) < p_retrait
    montant = np.round(15_000 * np.exp(rng.normal(0, 0.8, n)), -2)
    for est_retrait, m in zip(retrait, montant):
        if est_retrait:
            if liquide >= m:
                liquide, elec = liquide - m, elec + m
            else:
                refus += 1
        else:
            if elec >= m:
                liquide, elec = liquide + m, elec - m
            else:
                refus += 1
    return refus

parts = np.arange(0.3, 0.95, 0.05)
res = []
for part in parts:
    refus = np.array([journee(part * 1e6, 1e6, rng) for _ in range(3000)])
    res.append((part, np.mean(refus > 0), refus.mean()))
res = pd.DataFrame(res, columns=["part liquide", "P(au moins un refus)",
                                 "refus moyens"])
print(res.round(3).iloc[::2].to_string(index=False))
meilleur = res.loc[res["P(au moins un refus)"].idxmin()]
print(f"meilleure répartition : {meilleur['part liquide']:.0%} en liquide")

fig, ax = plt.subplots(figsize=(6, 2.7))
ax.plot(res["part liquide"], res["P(au moins un refus)"], "o-", ms=4)
ax.set_xlabel("part de la trésorerie en liquide")
ax.set_ylabel("P(au moins un refus)")
ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")

mc = microcredits()
mod = smf.logit("defaut ~ np.log(revenu_k) + np.log(montant_k)"
                " + anciennete + mobile_money + C(activite)",
                data=mc).fit(disp=0)
pd_i = mod.predict(mc).to_numpy()
ead = mc["montant_k"].to_numpy() * 1000          # FCFA
lgd = 0.60
pa = np.sum(pd_i * lgd * ead)
print(f"encours total : {ead.sum() / 1e6:.0f} M FCFA")
print(f"perte attendue : {pa / 1e6:.1f} M FCFA"
      f" ({pa / ead.sum():.1%} de l'encours)")

seuil = stats.norm.ppf(pd_i)

def pertes_portefeuille(rho, n_annees, rng):
    out = np.empty(n_annees)
    for k in range(n_annees):
        z = rng.standard_normal()
        y = np.sqrt(rho) * z + np.sqrt(1 - rho) * \
            rng.standard_normal(pd_i.size)
        out[k] = np.sum((y < seuil) * lgd * ead)
    return out / 1e6

resultats = {}
for rho in [0.0, 0.05, 0.15]:
    l = pertes_portefeuille(rho, 20_000, rng)
    resultats[rho] = l
    q999 = np.quantile(l, 0.999)
    print(f"rho = {rho:.2f} : moyenne {l.mean():5.1f} | q99 %"
          f" {np.quantile(l, 0.99):5.1f} | q99,9 % {q999:5.1f}"
          f" | fonds propres {q999 - l.mean():5.1f}")
print("(en millions de FCFA)")

fig, ax = plt.subplots(figsize=(6, 2.8))
for rho, c in [(0.0, "#257de0"), (0.15, "#f47230")]:
    ax.hist(resultats[rho], bins=120, range=(0, 180), density=True,
            alpha=0.6, color=c, label=f"rho = {rho}")
ax.set_xlabel("perte annuelle (M FCFA)")
ax.set_yticks([])
ax.legend()
