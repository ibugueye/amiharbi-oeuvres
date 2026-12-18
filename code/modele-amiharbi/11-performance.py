"""Code du chapitre 11-performance - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.formula.api as smf

pd.set_option("display.width", 78)

from donnees_kerjen import panel_points_de_vente

pv = panel_points_de_vente()
print(pv.head())
print(pv.describe().loc[["mean", "std", "min", "max"]].round(2))

print(pv.corr().round(2))

lineaire = smf.ols("marge_pct ~ D + A + H", data=pv).fit()
print(lineaire.summary().tables[1])
print(f"R² = {lineaire.rsquared:.3f}")

multi = smf.ols("np.log(marge_pct) ~ np.log(D) + np.log(A) + np.log(H)",
                data=pv).fit()
print(multi.summary().tables[1])
print(f"R² (en logarithme) = {multi.rsquared:.3f}")

somme = multi.params[1:].sum()
test = multi.t_test("np.log(D) + np.log(A) + np.log(H) = 1")
ic = test.conf_int()[0]
print(f"somme des élasticités : {somme:.2f}"
      f"  [IC 95 % : {ic[0]:.2f} ; {ic[1]:.2f}]")
print(f"p-valeur du test 'somme = 1' : {float(test.pvalue):.3f}")

from sklearn.model_selection import LeaveOneOut

erreurs = {"linéaire": [], "multiplicative": []}
for appr, test in LeaveOneOut().split(pv):
    a, t = pv.iloc[appr], pv.iloc[test]
    m1 = smf.ols("marge_pct ~ D + A + H", data=a).fit()
    m2 = smf.ols("np.log(marge_pct) ~ np.log(D) + np.log(A) + np.log(H)",
                 data=a).fit()
    y = t["marge_pct"].iloc[0]
    erreurs["linéaire"].append(m1.predict(t).iloc[0] - y)
    erreurs["multiplicative"].append(np.exp(m2.predict(t).iloc[0]) - y)
for k, e in erreurs.items():
    print(f"{k:15s} erreur quadratique moyenne : "
          f"{np.sqrt(np.mean(np.square(e))):.2f} point de marge")

pv["prevue"] = np.exp(multi.fittedvalues)
fig, ax = plt.subplots(figsize=(3.8, 3.6))
ax.scatter(pv["prevue"], pv["marge_pct"], s=28, color="#3a6ea5")
lim = [2, 17]
ax.plot(lim, lim, color="#9a9a9a", ls="--", lw=0.8)
ax.set_xlim(lim)
ax.set_ylim(lim)
ax.set_xlabel("marge prévue (%)")
ax.set_ylabel("marge observée (%)")
ax.set_aspect("equal")

from statsmodels.stats.outliers_influence import variance_inflation_factor

X = np.log(pv[["D", "A", "H"]]).assign(constante=1.0)
for i, k in enumerate(["D", "A", "H"]):
    print(f"VIF de {k} : {variance_inflation_factor(X.values, i):.2f}")

elast = {"D": multi.params["np.log(D)"], "A": multi.params["np.log(A)"],
         "H": multi.params["np.log(H)"]}

def marge_prevue(d, a, h):
    return np.exp(multi.params["Intercept"]) * d ** elast["D"] \
        * a ** elast["A"] * h ** elast["H"]

base = marge_prevue(pv["D"], pv["A"], pv["H"])
gains = pd.DataFrame({
    k: marge_prevue(*(np.minimum(pv[f] + (0.1 if f == k else 0), 1)
                      for f in ["D", "A", "H"])) - base
    for k in ["D", "A", "H"]})
pv["priorite"] = gains.idxmax(axis=1)
print(pv["priorite"].value_counts().to_string())
print(pd.concat([pv[["D", "A", "H"]], gains.add_prefix("gain_")],
                axis=1).loc[["PV36", "PV12", "PV18"]].round(2))

avant = marge_prevue(0.50, 0.27, 0.73)
apres = marge_prevue(0.80, 0.67, 0.87)
print(f"marge prévue avant : {avant:.1f} %   après : {apres:.1f} %")
for k, (v0, v1) in {"D": (0.50, 0.80), "A": (0.27, 0.67),
                    "H": (0.73, 0.87)}.items():
    part = elast[k] * np.log(v1 / v0) / np.log(apres / avant)
    print(f"  part due à {k} : {part:.0%}")

plt.show()
