"""Chapitre 7 - Tests d'hypothèses
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest
from statsmodels.stats.multitest import multipletests
from donnees_ngor import debarquements

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)
deb = debarquements()
ligne = deb[deb["engin"] == "ligne"]

sept = ligne[ligne["mois"] == 9]["prise_kg"].to_numpy()
x = rng.choice(sept, size=25, replace=False)
mu0 = 46
t_obs = (x.mean() - mu0) / (x.std(ddof=1) / np.sqrt(x.size))
p_uni = stats.t.cdf(t_obs, df=x.size - 1)
print(f"moyenne observée : {x.mean():.2f} kg")
print(f"statistique t    : {t_obs:.3f}")
print(f"valeur p (unilatérale, mu < 46) : {p_uni:.4f}")

res = stats.ttest_1samp(x, popmean=mu0, alternative="less")
print(f"scipy : t = {res.statistic:.3f}, p = {res.pvalue:.4f}")

# H0 : on décale les prises de septembre pour que leur moyenne soit 46 kg
h0 = sept * mu0 / sept.mean()
sim = rng.choice(h0, size=(50_000, 25))
t_sim = (sim.mean(axis=1) - mu0) / (sim.std(axis=1, ddof=1) / 5)
print(f"valeur p simulée : {np.mean(t_sim <= t_obs):.4f}")

g = np.linspace(-5, 4, 400)
fig, ax = plt.subplots(figsize=(6, 2.8))
ax.hist(t_sim, bins=120, density=True, color="#257de0", alpha=0.5,
        label="simulation sous H0")
ax.plot(g, stats.t.pdf(g, 24), color="#333333", lw=1.2, label="Student t(24)")
ax.fill_between(g[g <= t_obs], stats.t.pdf(g[g <= t_obs], 24),
                color="#9a9a9a", alpha=0.7)
ax.axvline(t_obs, color="#f47230", lw=1.2)
ax.set_xlabel("statistique t")
ax.legend()

def pvaleurs(mediane_vraie, n=25, R=20_000):
    x = stats.lognorm(0.55, scale=mediane_vraie).rvs(size=(R, n),
                                                    random_state=rng)
    return stats.ttest_1samp(np.log(x), popmean=np.log(40), axis=1,
                             alternative="less").pvalue

p0, p1 = pvaleurs(40), pvaleurs(40 * 0.9)
fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.6), sharey=True)
for ax, p, titre in [(axes[0], p0, "H0 vraie (médiane 40 kg)"),
                     (axes[1], p1, "H0 fausse (médiane 36 kg)")]:
    ax.hist(p, bins=20, range=(0, 1), color="#257de0")
    ax.set_title(titre, loc="left", fontsize=9)
    ax.set_xlabel("valeur p")
print(f"H0 vraie  : P(p < 0,05) = {np.mean(p0 < 0.05):.3f}")
print(f"H0 fausse : P(p < 0,05) = {np.mean(p1 < 0.05):.3f}  (puissance)")

tailles = [10, 25, 50, 100, 200, 400]

def puissance(baisse, n, R=4000):
    loi = stats.lognorm(0.55, scale=40 * (1 - baisse))
    y = np.log(loi.rvs(size=(R, n), random_state=rng))
    p = stats.ttest_1samp(y, np.log(40), axis=1,
                          alternative="less").pvalue
    return np.mean(p < 0.05)

fig, ax = plt.subplots(figsize=(6, 2.8))
for baisse in [0.05, 0.10, 0.20]:
    pw = [puissance(baisse, n) for n in tailles]
    ax.plot(tailles, pw, "o-", ms=4, label=f"baisse de {baisse:.0%}")
    print(f"baisse {baisse:4.0%} : " +
          " ".join(f"{v:.2f}" for v in pw))
print("(colonnes : n =", tailles, ")")
ax.axhline(0.8, color="#333333", lw=0.8, ls="--")
ax.set_xscale("log")
ax.set_xlabel("nombre de sorties pesées")
ax.set_ylabel("puissance")
ax.legend()

fev = rng.choice(ligne.loc[ligne["mois"] == 2, "prise_kg"], 25,
                 replace=False)
aou = rng.choice(ligne.loc[ligne["mois"] == 8, "prise_kg"], 25,
                 replace=False)
print(f"février : {fev.mean():.1f} kg | août : {aou.mean():.1f} kg")
r = stats.ttest_ind(fev, aou, equal_var=False)
print(f"Welch sur les kg  : t = {r.statistic:.2f}, p = {r.pvalue:.4f}")
r = stats.ttest_ind(np.log(fev), np.log(aou), equal_var=False)
print(f"Welch sur les log : t = {r.statistic:.2f}, p = {r.pvalue:.4f}")
ic = np.exp(r.confidence_interval(0.95))
print(f"rapport des moyennes géométriques : "
      f"{np.exp(np.log(fev).mean() - np.log(aou).mean()):.2f}"
      f"  IC 95 % [{ic[0]:.2f} ; {ic[1]:.2f}]")

n_pir = 20
talent = np.exp(rng.normal(0, 0.35, n_pir))
mars = 45 * 1.15 * talent * np.exp(rng.normal(0, 0.12, n_pir))
sept = 45 * talent * np.exp(rng.normal(0, 0.12, n_pir))
print(pd.DataFrame({"mars": mars, "septembre": sept}).head().round(1))
r = stats.ttest_rel(np.log(mars), np.log(sept))
print(f"test apparié               : t = {r.statistic:5.2f},"
      f" p = {r.pvalue:.1e}")
r = stats.ttest_ind(np.log(mars), np.log(sept), equal_var=False)
print(f"test (à tort) indépendant  : t = {r.statistic:5.2f},"
      f" p = {r.pvalue:.3f}")

jours = deb.groupby("date").agg(saison=("saison", "first"),
                                mer=("mer", "first"))
tab = pd.crosstab(jours["saison"], jours["mer"])
agitees = tab.loc[["froide", "chaude"], "agitée"].to_numpy()
totaux = tab.loc[["froide", "chaude"]].sum(axis=1).to_numpy()
print(f"proportions : {agitees / totaux}")
z, p = proportions_ztest(agitees, totaux, alternative="larger")
print(f"z = {z:.2f}, p = {p:.3f}")

def puissance_prop(n_jours, R=20_000):
    k1 = rng.binomial(n_jours, 0.12, R)
    k2 = rng.binomial(n_jours, 0.06, R)
    p_pool = (k1 + k2) / (2 * n_jours)
    se = np.sqrt(p_pool * (1 - p_pool) * 2 / n_jours)
    z = (k1 - k2) / n_jours / np.where(se > 0, se, np.inf)
    return np.mean(z > stats.norm.ppf(0.95))

for annees in [1, 2, 3, 5]:
    print(f"{annees} an(s) : puissance {puissance_prop(182 * annees):.2f}")

# 40 pirogues à la ligne de MÊME loi : toute « différence » est fortuite
R, m = 2000, 40
faux = {"aucune": 0, "bonferroni": 0, "holm": 0, "fdr_bh": 0}
for _ in range(R):
    y = rng.normal(np.log(40), 0.55, size=(m, 30))   # log-prises
    p = stats.ttest_1samp(y, popmean=np.log(40), axis=1).pvalue
    faux["aucune"] += np.any(p < 0.05)
    for methode in ["bonferroni", "holm", "fdr_bh"]:
        faux[methode] += multipletests(p, 0.05, method=methode)[0].any()
for k, v in faux.items():
    print(f"{k:11s}: P(au moins une fausse découverte) = {v / R:.3f}")

grand = stats.lognorm(0.55, scale=40.4).rvs(200_000, random_state=rng)
r = stats.ttest_1samp(grand, popmean=40 * np.exp(0.55**2 / 2))
print(f"effet : {grand.mean() - 40 * np.exp(0.55**2 / 2):+.2f} kg,"
      f" p = {r.pvalue:.1e}")
