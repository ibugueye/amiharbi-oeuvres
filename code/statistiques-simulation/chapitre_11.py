"""Chapitre 11 - Régression logistique et modèles linéaires généralisés
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from donnees_modeles import microcredits, pannes_moteur

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)


def tableau(m):
    t = pd.DataFrame({"coef": m.params, "es": m.bse, "z": m.tvalues,
                      "p": m.pvalues})
    ci = m.conf_int()
    t["IC 2,5 %"], t["IC 97,5 %"] = ci[0], ci[1]
    return t.round(3)

mc = microcredits()
print(mc.head())
print(f"taux de défaut global : {mc['defaut'].mean():.3f}")
print(mc.groupby("activite")["defaut"].agg(["size", "mean"]).round(3))

mod = smf.logit("defaut ~ np.log(revenu_k) + np.log(montant_k)"
                " + anciennete + mobile_money"
                " + C(activite, Treatment('ligne'))", data=mc).fit(disp=0)
noms = {"Intercept": "constante", "mobile_money[T.True]": "mobile money",
        "np.log(revenu_k)": "log revenu", "np.log(montant_k)": "log montant",
        "anciennete": "ancienneté"}
for a in ["casier", "filet", "mareyage"]:
    noms[f"C(activite, Treatment('ligne'))[T.{a}]"] = a
t = tableau(mod).rename(index=noms)
print(t)

rc = np.exp(mod.conf_int())
rc["rapport de cotes"] = np.exp(mod.params)
rc = rc.rename(index=noms)
rc.columns = ["IC 2,5 %", "IC 97,5 %", "rapport de cotes"]
print(rc.iloc[1:, [2, 0, 1]].round(3))

profils = pd.DataFrame({
    "revenu_k": [120, 180, 300, 180],
    "montant_k": [500, 300, 300, 300],
    "anciennete": [1, 5, 12, 5],
    "mobile_money": [False, True, True, False],
    "activite": ["casier", "ligne", "mareyage", "ligne"],
})
profils["P(défaut)"] = mod.predict(profils).round(3)
print(profils)

g = pd.DataFrame({"montant_k": np.linspace(50, 1500, 200),
                  "revenu_k": 180, "anciennete": 5, "activite": "ligne"})
fig, ax = plt.subplots(figsize=(6, 2.8))
for mm, c in [(False, "#f47230"), (True, "#257de0")]:
    g["mobile_money"] = mm
    ax.plot(g["montant_k"], mod.predict(g), color=c,
            label="mobile money" if mm else "sans mobile money")
ax.set_xlabel("montant emprunté (milliers de FCFA)")
ax.set_ylabel("probabilité de défaut")
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
ax.legend()

mc["p_hat"] = mod.predict(mc)
mc["decile"] = pd.qcut(mc["p_hat"], 10, labels=False)
cal = mc.groupby("decile").agg(prevu=("p_hat", "mean"),
                               observe=("defaut", "mean"),
                               n=("defaut", "size"))
print(cal.round(3))

for s in [0.10, 0.20, 0.30]:
    refuse = mc["p_hat"] > s
    tab = pd.crosstab(refuse, mc["defaut"])
    detectes = tab.loc[True, 1] / mc["defaut"].sum()
    bons_refuses = tab.loc[True, 0] / (1 - mc["defaut"]).sum()
    print(f"seuil {s:.2f} : défauts détectés {detectes:.1%},"
          f" bons dossiers refusés {bons_refuses:.1%}")

p1 = mc.loc[mc["defaut"] == 1, "p_hat"]
p0 = mc.loc[mc["defaut"] == 0, "p_hat"]
auc = stats.mannwhitneyu(p1, p0).statistic / (len(p1) * len(p0))
print(f"AUC = {auc:.3f}")

seuils = np.sort(mc["p_hat"].unique())[::-1]
tpr = [(p1 >= s).mean() for s in seuils]
fpr = [(p0 >= s).mean() for s in seuils]
fig, ax = plt.subplots(figsize=(3.6, 3.4))
ax.plot([0] + fpr, [0] + tpr)
ax.plot([0, 1], [0, 1], color="#9a9a9a", lw=0.8, ls="--")
ax.set_xlabel("bons dossiers refusés")
ax.set_ylabel("défauts détectés")
ax.set_aspect("equal")

pm = pannes_moteur()
print(pm.head())
print(pm["pannes"].value_counts().sort_index().to_dict())

pm["log_expo"] = np.log(pm["heures"] / 1000)
pois = smf.glm("pannes ~ age_moteur + entretien", data=pm,
               family=sm.families.Poisson(), offset=pm["log_expo"]).fit()
print(tableau(pois))
print("facteurs multiplicatifs :")
print(np.exp(pois.params).round(3))

disp = pois.pearson_chi2 / pois.df_resid
print(f"dispersion estimée : {disp:.2f}")

quasi = smf.glm("pannes ~ age_moteur + entretien", data=pm,
                family=sm.families.Poisson(),
                offset=pm["log_expo"]).fit(scale="X2")
nb = smf.negativebinomial("pannes ~ age_moteur + entretien", data=pm,
                          offset=pm["log_expo"]).fit(disp=0)
comp = pd.DataFrame({
    "Poisson coef": pois.params, "Poisson es": pois.bse,
    "quasi es": quasi.bse,
    "NB coef": nb.params.iloc[:3], "NB es": nb.bse.iloc[:3]})
print(comp.round(3))
print(f"alpha (binomiale négative) : {nb.params['alpha']:.3f}")

couv = {"Poisson": 0, "binomiale négative": 0}
R = 300
for b in range(R):
    d = pannes_moteur(graine=5000 + b)
    d["log_expo"] = np.log(d["heures"] / 1000)
    m1 = smf.glm("pannes ~ age_moteur + entretien", data=d,
                 family=sm.families.Poisson(),
                 offset=d["log_expo"]).fit()
    m2 = smf.negativebinomial("pannes ~ age_moteur + entretien", data=d,
                              offset=d["log_expo"]).fit(disp=0)
    for nom, m in [("Poisson", m1), ("binomiale négative", m2)]:
        a, h = m.conf_int().loc["age_moteur"]
        couv[nom] += a <= 0.12 <= h
for nom, c in couv.items():
    print(f"{nom:19s}: couverture réelle {c / R:.3f}")
