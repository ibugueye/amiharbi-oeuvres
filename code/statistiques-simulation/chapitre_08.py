"""Chapitre 8 - Tests non paramétriques et tableaux de contingence
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from donnees_ngor import debarquements

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)
deb = debarquements()
ligne = deb[deb["engin"] == "ligne"]

x = np.array([31.0, 52.5, 18.2, 4800.0, 44.1])
print("valeurs :", x)
print("rangs   :", stats.rankdata(x))

fev = rng.choice(ligne.loc[ligne["mois"] == 2, "prise_kg"], 25,
                 replace=False)
aou = rng.choice(ligne.loc[ligne["mois"] == 8, "prise_kg"], 25,
                 replace=False)
r = stats.mannwhitneyu(fev, aou, alternative="two-sided")
print(f"U = {r.statistic:.0f}, p = {r.pvalue:.4f}")
print(f"P(prise de février > prise d'août) estimée : "
      f"{r.statistic / (25 * 25):.2f}")

def puissances(rapport, n=25, R=4000):
    a = stats.lognorm(0.55, scale=40 * rapport).rvs((R, n),
                                                    random_state=rng)
    b = stats.lognorm(0.55, scale=40).rvs((R, n), random_state=rng)
    p_t = stats.ttest_ind(a, b, axis=1, equal_var=False).pvalue
    p_u = stats.mannwhitneyu(a, b, axis=1).pvalue
    return np.mean(p_t < 0.05), np.mean(p_u < 0.05)

print(f"{'rapport':>8s} {'Welch':>7s} {'Mann-Whitney':>13s}")
for rapport in [1.0, 1.2, 1.4, 1.6]:
    pt, pu = puissances(rapport)
    print(f"{rapport:8.1f} {pt:7.3f} {pu:13.3f}")

talent = np.exp(rng.normal(0, 0.35, 20))
mars = 45 * 1.15 * talent * np.exp(rng.normal(0, 0.12, 20))
sept = 45 * talent * np.exp(rng.normal(0, 0.12, 20))
r = stats.wilcoxon(mars, sept)
print(f"Wilcoxon signé : W = {r.statistic:.0f}, p = {r.pvalue:.2e}")
print(f"différences positives : {(mars > sept).sum()} sur 20")

groupes = [g["prise_kg"].to_numpy() for _, g in ligne.groupby("espece")]
prix = [g["prix_kg"].to_numpy() for _, g in ligne.groupby("espece")]
print("espèces :", ", ".join(sorted(ligne["espece"].unique())))
print("prises  : Kruskal-Wallis p = "
      f"{stats.kruskal(*groupes).pvalue:.3f}"
      f" | ANOVA (log) p = "
      f"{stats.f_oneway(*[np.log(g) for g in groupes]).pvalue:.3f}")
p_prix = stats.kruskal(*prix).pvalue
print("prix    : Kruskal-Wallis p =",
      f"{p_prix:.1e}" if p_prix > 0 else "< 1e-300")

jours = deb.groupby("date").agg(saison=("saison", "first"),
                                mer=("mer", "first"))
obs = pd.crosstab(jours["saison"], jours["mer"])
res = stats.chi2_contingency(obs, correction=False)
print("observés :\n", obs)
print("attendus :\n", pd.DataFrame(res.expected_freq, index=obs.index,
                                    columns=obs.columns).round(1))
print(f"chi2 = {res.statistic:.3f}, ddl = {res.dof},"
      f" p = {res.pvalue:.3f}")

tab = np.array([[0, 14],     # équipées : accident, pas d'accident
                [5, 21]])    # non équipées
r = stats.fisher_exact(tab, alternative="less")
print(f"Fisher exact (unilatéral) : p = {r.pvalue:.3f}")
r2 = stats.chi2_contingency(tab, correction=False)
print(f"khi-deux (non valide ici) : p = {r2.pvalue:.3f},"
      f" plus petit attendu = {r2.expected_freq.min():.2f}")

nj = deb.groupby("date").agg(mer=("mer", "first"),
                             sorties=("pirogue", "size"))
calmes = nj[(nj["mer"] == "calme")
            & (nj.index.dayofweek != 4)]["sorties"]
loi = stats.binom(40, 0.85)
# classes : <=30, 31, ..., 37, >=38 (attendus >= 5 dans chaque classe)
bornes = [30, 31, 32, 33, 34, 35, 36, 37]
obs = [np.sum(calmes <= 30)] + [np.sum(calmes == k) for k in bornes[1:]] \
      + [np.sum(calmes >= 38)]
p = [loi.cdf(30)] + [loi.pmf(k) for k in bornes[1:]] + [loi.sf(37)]
att = np.array(p) * calmes.size
print("observés :", [int(o) for o in obs])
print("attendus :", att.round(1))
r = stats.chisquare(obs, att)
print(f"chi2 = {r.statistic:.2f}, p = {r.pvalue:.3f}")

echantillonneur = np.random.default_rng(11)
x = echantillonneur.choice(
    ligne.loc[ligne["saison"] == "chaude", "prise_kg"], 60, replace=False)
candidats = {"log-normale(0,55 ; 40)": stats.lognorm(0.55, scale=40),
             "exponentielle(46)": stats.expon(scale=46)}
xs = np.sort(x)
fig, ax = plt.subplots(figsize=(6, 2.9))
ax.step(xs, np.arange(1, 61) / 60, where="post", color="#333333",
        label="empirique")
g = np.linspace(0, xs.max(), 400)
for (nom, loi), c in zip(candidats.items(), ["#257de0", "#f47230"]):
    r = stats.kstest(x, loi.cdf)
    ax.plot(g, loi.cdf(g), color=c, label=f"{nom} : p = {r.pvalue:.3f}")
    print(f"{nom:24s} D = {r.statistic:.3f}  p = {r.pvalue:.4f}")
ax.set_xlabel("prise (kg)")
ax.legend(fontsize=8)

def ks_parametrique(x, famille, B=999, rng=rng):
    params = famille.fit(x, floc=0)
    d_obs = stats.kstest(x, famille(*params).cdf).statistic
    d_sim = np.empty(B)
    for b in range(B):
        y = famille(*params).rvs(x.size, random_state=rng)
        d_sim[b] = stats.kstest(y, famille(*famille.fit(y, floc=0)).cdf) \
            .statistic
    p_naif = stats.kstest(x, famille(*params).cdf).pvalue
    return d_obs, p_naif, (1 + np.sum(d_sim >= d_obs)) / (B + 1)

for nom, fam in [("log-normale", stats.lognorm), ("gamma", stats.gamma),
                 ("exponentielle", stats.expon)]:
    d, p_naif, p_boot = ks_parametrique(x, fam, B=499)
    print(f"{nom:13s} D = {d:.3f} | p naïf = {p_naif:.3f}"
          f" | p simulé = {p_boot:.3f}")

echantillonneur = np.random.default_rng(8)
for n in [20, 60, 500]:
    e = echantillonneur.choice(ligne["prise_kg"], n, replace=False)
    print(f"n = {n:3d} : Shapiro kg p = {stats.shapiro(e).pvalue:.1e}"
          f" | Shapiro log p = {stats.shapiro(np.log(e)).pvalue:.3f}")
