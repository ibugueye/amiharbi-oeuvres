"""Chapitre 10 - La régression linéaire
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)


def tableau(m):
    """Tableau compact des coefficients d'un modèle statsmodels."""
    t = pd.DataFrame({"coef": m.params, "es": m.bse, "t": m.tvalues,
                      "p": m.pvalues})
    ci = m.conf_int()
    t["IC 2,5 %"], t["IC 97,5 %"] = ci[0], ci[1]
    return t.round(4)

from donnees_modeles import marche_thiof

mt = marche_thiof()
print(mt.head())
print(mt[["quantite_t", "prix_kg"]].describe().round(2))

x, y = mt["quantite_t"].to_numpy(), mt["prix_kg"].to_numpy()
b1 = np.cov(x, y, ddof=1)[0, 1] / np.var(x, ddof=1)
b0 = y.mean() - b1 * x.mean()
print(f"pente     b1 = {b1:8.1f} FCFA/kg par tonne")
print(f"constante b0 = {b0:8.1f} FCFA/kg")

mod1 = smf.ols("prix_kg ~ quantite_t", data=mt).fit()
print(tableau(mod1))
print(f"R2 = {mod1.rsquared:.3f}   écart-type résiduel = "
      f"{np.sqrt(mod1.scale):.0f} FCFA/kg")

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.8))
axes[0].scatter(x, y, s=8, alpha=0.5)
g = np.linspace(x.min(), x.max(), 100)
axes[0].plot(g, b0 + b1 * g, color="#f47230")
axes[0].set_xlabel("quantité débarquée (t)")
axes[0].set_ylabel("prix (FCFA/kg)")
axes[1].scatter(mod1.fittedvalues, mod1.resid, s=8, alpha=0.5)
axes[1].axhline(0, color="#333333", lw=0.8)
axes[1].set_xlabel("valeur ajustée")
axes[1].set_ylabel("résidu")
fig.tight_layout()

mod2 = smf.ols("np.log(prix_kg) ~ np.log(quantite_t)", data=mt).fit()
print(mod2.params.round(4))
LQ = "np.log(quantite_t)"
print(f"élasticité : {mod2.params[LQ]:.3f}"
      f"  IC 95 % {mod2.conf_int().loc[LQ].round(3).tolist()}")
print(f"R2 = {mod2.rsquared:.3f}")

mod3 = smf.ols("np.log(prix_kg) ~ np.log(quantite_t) + fete + weekend",
               data=mt).fit()
print(tableau(mod3))
print(f"R2 = {mod3.rsquared:.3f}")

for nom in ["fete[T.True]", "weekend[T.True]"]:
    b = mod3.params[nom]
    print(f"{nom:16s}: x {np.exp(b):.3f}  (soit {np.exp(b) - 1:+.1%})")

formules = {
    "quantité seule": "np.log(prix_kg) ~ np.log(quantite_t)",
    "+ fête, week-end": "np.log(prix_kg) ~ np.log(quantite_t)"
                        " + fete + weekend",
    "+ saison": "np.log(prix_kg) ~ np.log(quantite_t)"
                " + fete + weekend + saison",
}
for nom, f in formules.items():
    m = smf.ols(f, data=mt).fit()
    print(f"{nom:18s} élasticité {m.params[LQ]:+.3f}"
          f" (es {m.bse[LQ]:.3f})  R2 {m.rsquared:.3f}")

def elasticites(lien, R=500, n=365):
    """lien : effet des fêtes sur le log des quantités débarquées."""
    res = []
    for _ in range(R):
        fete = rng.random(n) < 0.03
        lq = rng.normal(0.2, 0.35, n) + lien * fete
        lp = 8.4 - 0.35 * lq + 0.18 * fete + rng.normal(0, 0.08, n)
        X1 = sm.add_constant(lq)
        X2 = sm.add_constant(np.column_stack([lq, fete]))
        res.append([sm.OLS(lp, X1).fit().params[1],
                    sm.OLS(lp, X2).fit().params[1]])
    return np.mean(res, axis=0)

for lien in [0.0, 0.5, 1.0]:
    sans, avec = elasticites(lien)
    print(f"lien fête->quantité {lien:.1f} : sans fête {sans:+.3f}"
          f" | avec fête {avec:+.3f}   (vraie : -0.350)")

from donnees_ngor import debarquements
deb = debarquements()
mod_deb = smf.ols("np.log(prise_kg) ~ C(engin) * saison", data=deb).fit()
print(mod_deb.params.round(3))
print(f"vrai effet de la saison froide : ln(1,3) = {np.log(1.3):.3f}")

nouveau = pd.DataFrame({"quantite_t": [0.8, 2.0, 2.0],
                        "fete": [False, False, True],
                        "weekend": [False, False, False]})
pred = mod3.get_prediction(nouveau).summary_frame(alpha=0.05)
cols = ["mean", "mean_ci_lower", "mean_ci_upper", "obs_ci_lower",
        "obs_ci_upper"]
print(np.exp(pred[cols]).round(-1))

grille = pd.DataFrame({"quantite_t": np.linspace(0.4, 3.2, 100),
                       "fete": False, "weekend": False})
p = np.exp(mod3.get_prediction(grille).summary_frame())
ordinaires = mt[~mt["fete"] & ~mt["weekend"]]
fig, ax = plt.subplots(figsize=(6, 3))
ax.scatter(ordinaires["quantite_t"], ordinaires["prix_kg"], s=8,
           alpha=0.5)
q = grille["quantite_t"]
ax.fill_between(q, p["obs_ci_lower"], p["obs_ci_upper"],
                color="#f47230", alpha=0.15)
ax.fill_between(q, p["mean_ci_lower"], p["mean_ci_upper"],
                color="#f47230", alpha=0.45)
ax.plot(q, p["mean"], color="#f47230")
ax.set_xlabel("quantité débarquée (t)")
ax.set_ylabel("prix (FCFA/kg)")

el = []
for b in range(1000):
    m = marche_thiof(graine=1000 + b)
    el.append(smf.ols("np.log(prix_kg) ~ np.log(quantite_t) + fete"
                      " + weekend", data=m).fit().params[LQ])
el = np.array(el)
print(f"moyenne des élasticités : {el.mean():.4f}  (vraie -0.35)")
print(f"écart-type sur 1000 ans : {el.std(ddof=1):.4f}")
print(f"erreur standard annoncée (une année) : {mod3.bse[LQ]:.4f}")
