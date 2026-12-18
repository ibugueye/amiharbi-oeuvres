"""Chapitre 12 - Séries temporelles
Statistiques et simulation avec Python - Amiharbi Gueye"""

import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm
from statsmodels.tsa.stattools import acf, adfuller
from statsmodels.tsa.seasonal import seasonal_decompose
from donnees_modeles import tonnage_mensuel

warnings.filterwarnings("ignore")          # avertissements de statsmodels
pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

y = tonnage_mensuel()
print(y.head(3))
print(f"{len(y)} mois, de {y.index[0]:%m/%Y} à {y.index[-1]:%m/%Y}")
annuel = y.groupby(y.index.year).sum().round(0)
print(annuel.to_string())

fig, ax = plt.subplots(figsize=(6.2, 2.7))
ax.plot(y.index, y.values, lw=1.2)
ax.set_yscale("log")
ax.set_ylabel("tonnes (échelle log)")

ly = np.log(y)
dec = seasonal_decompose(ly, model="additive", period=12)
fig, axes = plt.subplots(3, 1, figsize=(6.2, 4.6), sharex=True)
for ax, serie, titre in [(axes[0], dec.trend, "tendance"),
                         (axes[1], dec.seasonal, "saisonnalité"),
                         (axes[2], dec.resid, "résidu")]:
    ax.plot(serie.index, serie.values, lw=1.1)
    ax.set_title(titre, loc="left", fontsize=9)
fig.tight_layout()
coef = dec.seasonal.iloc[:12]
coef.index = ["jan", "fév", "mar", "avr", "mai", "jun", "jul", "aoû",
              "sep", "oct", "nov", "déc"]
print("facteurs saisonniers (exp) :")
print(np.exp(coef).round(2).to_string())

def trace_acf(ax, serie, titre, nlags=36):
    s = serie.dropna()
    r = acf(s, nlags=nlags)
    ax.bar(range(1, nlags + 1), r[1:], width=0.6)
    b = 1.96 / np.sqrt(len(s))
    ax.axhspan(-b, b, color="#9a9a9a", alpha=0.25)
    ax.axhline(0, color="#333333", lw=0.6)
    ax.set_title(titre, loc="left", fontsize=9)
    ax.set_xlabel("décalage h (mois)")
    return r

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.7), sharey=True)
r1 = trace_acf(axes[0], ly, "log du tonnage")
r2 = trace_acf(axes[1], dec.resid, "résidu")
print("ACF du résidu, h = 1 à 3 :", r2[1:4].round(3))

n = 300
eps = rng.normal(0, 1, n)
ar = np.zeros(n)
for t in range(1, n):
    ar[t] = 0.7 * ar[t - 1] + eps[t]
marche = np.cumsum(eps)

fig, axes = plt.subplots(3, 1, figsize=(6.2, 4), sharex=True)
for ax, s, titre in [(axes[0], eps, "bruit blanc"),
                     (axes[1], ar, "AR(1), phi = 0,7"),
                     (axes[2], marche, "marche aléatoire")]:
    ax.plot(s, lw=0.9)
    ax.set_title(titre, loc="left", fontsize=9)
fig.tight_layout()
print("ACF de l'AR(1), h = 1 à 4 :", acf(ar, nlags=4)[1:].round(2))
print("valeurs théoriques 0,7^h  :", (0.7 ** np.arange(1, 5)).round(2))

for nom, s, reg in [("marche aléatoire", marche, "c"),
                    ("AR(1)", ar, "c"),
                    ("log tonnage (avec tendance)", ly, "ct")]:
    p = adfuller(s, regression=reg)[1]
    print(f"{nom:28s} p = {p:.4f}")

def regresseurs(index, t0=0):
    t = np.arange(t0, t0 + len(index))
    m = index.month
    return pd.DataFrame({"const": 1.0, "t": t,
                         "cos": np.cos(2 * np.pi * m / 12),
                         "sin": np.sin(2 * np.pi * m / 12)}, index=index)

X = regresseurs(ly.index)
mod = sm.tsa.SARIMAX(ly, exog=X, order=(1, 0, 0)).fit(disp=0)
res = pd.DataFrame({"coef": mod.params, "es": mod.bse}).round(4)
print(res)
amp = np.hypot(mod.params["cos"], mod.params["sin"])
print(f"amplitude saisonnière : {amp:.3f}  (simulateur : 0.25)")
print(f"tendance annuelle : {np.expm1(12 * mod.params['t']):+.1%}")

sar = sm.tsa.SARIMAX(ly, order=(1, 0, 0), seasonal_order=(0, 1, 1, 12),
                     trend="c").fit(disp=0)
print(pd.DataFrame({"coef": sar.params, "es": sar.bse}).round(4))
print(f"AIC régression+AR(1) : {mod.aic:.1f} | AIC SARIMA : {sar.aic:.1f}")

appr, test = ly[:"2024-12"], ly["2025-01":]
Xa, Xt = regresseurs(appr.index), regresseurs(test.index, t0=len(appr))
m_reg = sm.tsa.SARIMAX(appr, exog=Xa, order=(1, 0, 0)).fit(disp=0)
m_sar = sm.tsa.SARIMAX(appr, order=(1, 0, 0), seasonal_order=(0, 1, 1, 12),
                       trend="c").fit(disp=0)
prev = {
    "naïve saisonnière": appr[-12:].to_numpy(),
    "régression + AR(1)": m_reg.forecast(12, exog=Xt).to_numpy(),
    "SARIMA": m_sar.forecast(12).to_numpy(),
}
for nom, p in prev.items():
    err = np.exp(p) / np.exp(test.to_numpy()) - 1
    print(f"{nom:20s} erreur absolue moyenne : {np.mean(np.abs(err)):.1%}"
          f" | biais : {np.mean(err):+.1%}")

idx26 = pd.date_range("2026-01-01", periods=12, freq="MS")
X26 = regresseurs(idx26, t0=len(ly))
f = mod.get_forecast(12, exog=X26)
ic = f.conf_int(alpha=0.05)
fig, ax = plt.subplots(figsize=(6.2, 2.8))
ax.plot(y["2022":].index, y["2022":].values, lw=1.2, label="observé")
ax.plot(idx26, np.exp(f.predicted_mean), color="#f47230",
        label="prévision")
ax.fill_between(idx26, np.exp(ic.iloc[:, 0]), np.exp(ic.iloc[:, 1]),
                color="#f47230", alpha=0.2)
ax.set_ylabel("tonnes")
ax.legend()
print(f"tonnage prévu pour 2026 : {np.exp(f.predicted_mean).sum():.0f} t")

sims = mod.simulate(12, repetitions=10_000, anchor="end", exog=X26,
                    rng=rng)
traj = np.exp(np.asarray(sims).reshape(12, -1))
total = traj.sum(axis=0)
print(f"tonnage 2026 : médiane {np.median(total):.0f} t,"
      f" intervalle 90 % [{np.quantile(total, 0.05):.0f} ;"
      f" {np.quantile(total, 0.95):.0f}]")
print(f"P(total 2026 < 2 500 t) = {np.mean(total < 2500):.3f}")

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.7),
                         gridspec_kw={"width_ratios": [2, 1]})
axes[0].plot(idx26, traj[:, :100], color="#9a9a9a", lw=0.5, alpha=0.5)
axes[0].plot(idx26, np.exp(f.predicted_mean), color="#f47230")
axes[0].set_ylabel("tonnes")
axes[0].tick_params(axis="x", labelrotation=45)
axes[1].hist(total, bins=50, orientation="horizontal", color="#257de0")
axes[1].axhline(2500, color="#f47230", lw=1)
axes[1].set_xticks([])
axes[1].set_ylabel("tonnage annuel")
fig.tight_layout()
