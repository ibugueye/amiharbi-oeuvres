"""Chapitre 15 - La méthode de Monte-Carlo
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats, integrate

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)


def resume(v, nom=""):
    """Estimation de Monte-Carlo, erreur standard et IC à 95 %."""
    m, es = v.mean(), v.std(ddof=1) / np.sqrt(v.size)
    print(f"{nom:22s} {m:11.6g}  es {es:.2e}"
          f"  IC95 [{m - 1.96 * es:.6g} ; {m + 1.96 * es:.6g}]")
    return m, es

N = 100_000
x, y = rng.random(N), rng.random(N)
dedans = (x**2 + y**2 <= 1).astype(float)
resume(4 * dedans, "pi")

n = np.arange(1, N + 1)
est = 4 * np.cumsum(dedans) / n
es = 4 * np.sqrt((np.pi / 4) * (1 - np.pi / 4) / n)
fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.9))
axes[0].scatter(x[:2000], y[:2000], s=1.5,
                c=np.where(dedans[:2000] == 1, "#257de0", "#f47230"))
axes[0].set_aspect("equal")
axes[1].plot(n, est, lw=1)
axes[1].fill_between(n, np.pi - 1.96 * es, np.pi + 1.96 * es,
                     color="#9a9a9a", alpha=0.3)
axes[1].axhline(np.pi, color="#333333", lw=0.8)
axes[1].set_xscale("log")
axes[1].set_ylim(2.6, 3.7)
axes[1].set_xlabel("nombre de points")
fig.tight_layout()

loi = stats.lognorm(0.55, scale=40)
f = lambda x: max(0.0, 35 - x) * loi.pdf(x)
exact1, _ = integrate.quad(f, 0, 35)
print(f"d = 1 : quadrature {exact1:.5f}")
for d in [1, 10, 40, 400]:
    X = loi.rvs(size=(20_000, d), random_state=rng)
    resume(np.maximum(0, 35 - X.mean(axis=1)), f"d = {d}, Monte-Carlo")

PRIX = np.array([4500, 2500, 3500])
P_ESP = np.array([0.40, 0.35, 0.25])

def revenu(u_prise, u_esp, u_prix, u_carbu):
    """Revenu net d'une sortie à partir de quatre uniformes (inversion)."""
    prise = loi.ppf(u_prise)
    esp = np.searchsorted(np.cumsum(P_ESP), u_esp)
    prix = PRIX[esp] * np.exp(0.12 * stats.norm.ppf(u_prix))
    carbu = stats.norm(15_000, 3_000).ppf(u_carbu)
    return prise * prix - carbu

# valeur exacte, calculable ici par la linéarité de l'espérance
vrai = loi.mean() * (P_ESP @ PRIX) * np.exp(0.12**2 / 2) - 15_000
print(f"espérance exacte : {vrai:,.1f} FCFA")

N = 20_000
U = rng.random((4, N))
v_simple = revenu(*U)
m0, es0 = resume(v_simple, "Monte-Carlo simple")

U = rng.random((4, N // 2))                 # même budget : N évaluations
v_anti = 0.5 * (revenu(*U) + revenu(*(1 - U)))
m1, es1 = resume(v_anti, "antithétiques")
print(f"gain d'efficacité : {(es0 / es1) ** 2:.2f}")

U = rng.random((4, N))
h = revenu(*U)
C = loi.ppf(U[0])                            # la prise
b = np.cov(h, C)[0, 1] / np.var(C, ddof=1)
v_ctrl = h - b * (C - loi.mean())
print(f"corrélation revenu-prise : {np.corrcoef(h, C)[0, 1]:.3f}")
m2, es2 = resume(v_ctrl, "variable de contrôle")
print(f"gain d'efficacité : {(es0 / es2) ** 2:.2f}")

K = 100
par_strate = N // K
u_prise = (np.repeat(np.arange(K), par_strate)
           + rng.random(N)) / K              # un tirage stratifié
U = rng.random((4, N))
U[0] = u_prise
v_strat = revenu(*U).reshape(K, par_strate)
m3 = v_strat.mean()
es3 = np.sqrt(np.mean(v_strat.var(axis=1, ddof=1)) / N)
print(f"{'stratification':22s} {m3:11.6g}  es {es3:.2e}")
print(f"gain d'efficacité : {(es0 / es3) ** 2:.2f}")

seuil = 300
exact = loi.sf(seuil)
print(f"probabilité exacte : {exact:.3e}")
X = loi.rvs(N, random_state=rng)
p0, e0 = resume((X > seuil).astype(float), "Monte-Carlo simple")
print(f"tirages au-delà de 300 kg : {(X > seuil).sum()}")

g = stats.lognorm(0.55, scale=300)
Y = g.rvs(N, random_state=rng)
w = loi.pdf(Y) / g.pdf(Y)
p1, e1 = resume((Y > seuil) * w, "préférentiel")
print(f"erreur relative : simple {e0 / exact:.2f}"
      f" | préférentiel {e1 / exact:.4f}")
print(f"gain d'efficacité : {(e0 / e1) ** 2:,.0f}")

candidates = {
    "sigma 0,55, médiane 300": stats.lognorm(0.55, scale=300),
    "sigma 0,20, médiane 300": stats.lognorm(0.20, scale=300),
    "sigma 0,15, médiane 200": stats.lognorm(0.15, scale=200),
}
for nom, gg in candidates.items():
    est = []
    for _ in range(200):
        Y = gg.rvs(N, random_state=rng)
        est.append(np.mean((Y > seuil) * loi.pdf(Y) / gg.pdf(Y)))
    est = np.array(est) / exact
    print(f"{nom:24s} moyenne {est.mean():.3f}"
          f" | écart-type relatif {est.std():.3f}")

gains = {"antithétiques": (es0 / es1) ** 2,
         "contrôle": (es0 / es2) ** 2,
         "stratification": (es0 / es3) ** 2}
fig, ax = plt.subplots(figsize=(6, 2.2))
ax.barh(list(gains), list(gains.values()), color="#257de0", height=0.5)
ax.axvline(1, color="#333333", lw=0.8)
ax.set_xscale("log")
ax.set_xlabel("gain d'efficacité (facteur sur N)")
ax.invert_yaxis()
