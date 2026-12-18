"""Chapitre 14 - Fabriquer du hasard
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

def gcl(graine, n, a=16807, c=0, m=2**31 - 1):
    """Générateur « standard minimal » de Park et Miller."""
    x = np.empty(n, dtype=np.int64)
    x[0] = graine
    for k in range(1, n):
        x[k] = (a * x[k - 1] + c) % m
    return x / m

u = gcl(42, 100_000)
print(np.round(u[:6], 4).tolist())
print(f"moyenne {u.mean():.4f} (attendu 0,5) |"
      f" variance {u.var():.4f} (attendu {1 / 12:.4f})")

mauvais = gcl(1, 2048, a=65, c=1, m=2048)
bon = rng.random(2048)
fig, axes = plt.subplots(1, 2, figsize=(6.2, 3))
for ax, v, titre in [(axes[0], mauvais, "GCL a = 65, m = 2 048"),
                     (axes[1], bon, "PCG64 (NumPy)")]:
    ax.plot(v[:-1], v[1:], ".", ms=2)
    ax.set_title(titre, loc="left", fontsize=9)
    ax.set_aspect("equal")
fig.tight_layout()

def tests(u, nom):
    # 1. uniformité : khi-deux sur 20 classes
    eff = np.histogram(u, bins=20, range=(0, 1))[0]
    p_chi2 = stats.chisquare(eff).pvalue
    # 2. uniformité : Kolmogorov-Smirnov
    p_ks = stats.kstest(u, "uniform").pvalue
    # 3. indépendance : khi-deux sur les couples (10 x 10 cases)
    paires = np.histogram2d(u[:-1:2], u[1::2], bins=10,
                            range=[[0, 1], [0, 1]])[0]
    p_paires = stats.chisquare(paires.ravel()).pvalue
    print(f"{nom:14s} khi2 {p_chi2:.3f} | KS {p_ks:.3f}"
          f" | couples {p_paires:.3f}")

tests(gcl(1, 100_000, a=65, c=1, m=2048), "GCL mauvais")
tests(gcl(42, 100_000), "Park-Miller")
tests(rng.random(100_000), "PCG64")

u = rng.random(50_000)
x = -np.log(1 - u) * 5.0             # moyenne 5 minutes
fig, ax = plt.subplots(figsize=(6, 2.6))
ax.hist(x, bins=100, range=(0, 30), density=True, color="#257de0",
        alpha=0.7)
g = np.linspace(0, 30, 200)
ax.plot(g, stats.expon(scale=5).pdf(g), color="#f47230")
ax.set_xlabel("minutes")
print(f"moyenne {x.mean():.3f} | KS p = "
      f"{stats.kstest(x, stats.expon(scale=5).cdf).pvalue:.3f}")

especes = np.array(["thiof", "dorade", "capitaine"])
p = np.array([0.40, 0.35, 0.25])
cumul = np.cumsum(p)
u = rng.random(100_000)
tirage = especes[np.searchsorted(cumul, u)]
v, e = np.unique(tirage, return_counts=True)
print(dict(zip(v.tolist(), (e / e.sum()).round(4).tolist())))

loi = stats.gamma(a=3.2, scale=12.5)        # prises au casier (chapitre 6)
u = rng.random(5)
print("uniformes :", u.round(3))
print("gamma     :", loi.ppf(u).round(1))

def f_brute(t):
    return np.where((t >= 8) & (t <= 14), (t - 8) ** 2 * (14 - t), 0.0)

# enveloppe uniforme sur [8, 14] : M g(t) = max f
t_max = 8 + 2 * 6 / 3                 # maximum de f en t = 12
plafond = f_brute(t_max)
N = 20_000
y = rng.uniform(8, 14, N)
h = rng.uniform(0, plafond, N)
acc = h <= f_brute(y)
heures = y[acc]
print(f"taux d'acceptation : {acc.mean():.3f}")
const = 6**4 / 12                      # intégrale de f_brute sur [8, 14]
print(f"taux théorique 1/M : {const / (plafond * 6):.3f}")

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.7))
axes[0].plot(y[~acc][:1500], h[~acc][:1500], ".", ms=1.5,
             color="#bdbdbd")
axes[0].plot(y[acc][:1500], h[acc][:1500], ".", ms=1.5)
axes[0].set_xlabel("heure")
g = np.linspace(8, 14, 200)
axes[1].hist(heures, bins=50, density=True, color="#257de0", alpha=0.7)
axes[1].plot(g, f_brute(g) / const, color="#f47230")
axes[1].set_xlabel("heure de retour")
fig.tight_layout()

u1, u2 = rng.random(100_000), rng.random(100_000)
r = np.sqrt(-2 * np.log(u1))
z1, z2 = r * np.cos(2 * np.pi * u2), r * np.sin(2 * np.pi * u2)
print(f"moyennes {z1.mean():.4f} {z2.mean():.4f} |"
      f" écarts-types {z1.std():.4f} {z2.std():.4f}")
print(f"corrélation {np.corrcoef(z1, z2)[0, 1]:.4f} |"
      f" Shapiro (5 000 valeurs) p = {stats.shapiro(z1[:5000]).pvalue:.3f}")

mu = np.array([np.log(1.3), np.log(4500)])
sd = np.array([0.35, 0.15])
rho = -0.8
Sigma = np.array([[sd[0]**2, rho * sd[0] * sd[1]],
                  [rho * sd[0] * sd[1], sd[1]**2]])
L = np.linalg.cholesky(Sigma)
Z = rng.standard_normal((2, 50_000))
X = mu[:, None] + L @ Z
q, prix = np.exp(X)
print(f"corrélation des logarithmes : {np.corrcoef(X)[0, 1]:.3f}")
print(f"recette moyenne par jour : {np.mean(q * prix * 1000) / 1e6:.2f}"
      " millions de FCFA")
indep = (np.exp(rng.normal(mu[0], sd[0], 50_000))
         * np.exp(rng.normal(mu[1], sd[1], 50_000)) * 1000)
print(f"si l'on ignorait la corrélation : {indep.mean() / 1e6:.2f}"
      " millions de FCFA")

rho = 0.6
Zc = rng.multivariate_normal([0, 0], [[1, rho], [rho, 1]], size=5000)
U = stats.norm.cdf(Zc)                      # deux uniformes corrélées
prise = stats.lognorm(0.55, scale=40).ppf(U[:, 0])
carbu = stats.gamma(a=8, scale=2.5).ppf(U[:, 1])     # litres
print(f"Spearman : {stats.spearmanr(prise, carbu)[0]:.3f}")
fig, ax = plt.subplots(figsize=(6, 2.8))
ax.scatter(prise, carbu, s=3, alpha=0.3)
ax.set_xscale("log")
ax.set_xlabel("prise (kg, échelle log)")
ax.set_ylabel("carburant (litres)")

racine = np.random.SeedSequence(2026)
enfants = racine.spawn(4)                 # 4 flux indépendants
generateurs = [np.random.default_rng(s) for s in enfants]
for k, g in enumerate(generateurs):
    print(f"flux {k} : {g.random(3).round(4)}")
