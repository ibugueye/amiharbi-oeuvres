"""Chapitre 17 - Processus stochastiques
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

def ruine_exacte(k, N, p):
    if p == 0.5:
        return 1 - k / N
    r = (1 - p) / p
    return (r**k - r**N) / (1 - r**N)

def ruine_simulee(k, N, p, R, rng):
    ruines, durees = 0, []
    for _ in range(R):
        s, t = k, 0
        while 0 < s < N:
            s += 1 if rng.random() < p else -1
            t += 1
        ruines += s == 0
        durees.append(t)
    return ruines / R, np.mean(durees)

for p in [0.48, 0.50, 0.52, 0.55]:
    ps, d = ruine_simulee(5, 20, p, 10_000, rng)
    print(f"p = {p:.2f} : ruine exacte {ruine_exacte(5, 20, p):.3f},"
          f" simulée {ps:.3f} | durée moyenne {d:5.1f} jours")

fig, ax = plt.subplots(figsize=(6.2, 2.9))
for _ in range(30):
    s, traj = 5, [5]
    while 0 < s < 20:
        s += 1 if rng.random() < 0.52 else -1
        traj.append(s)
    ax.plot(traj, lw=0.8, color="#f47230" if s == 0 else "#257de0",
            alpha=0.7)
ax.axhline(0, color="#333333", lw=0.8)
ax.axhline(20, color="#333333", lw=0.8)
ax.set_xlabel("jours")
ax.set_ylabel("fonds (x 10 000 FCFA)")

lam, T = 12.0, 6.0                  # 12 arrivées par heure, de 8 h à 14 h

# méthode 1 : durées exponentielles
dates1 = np.cumsum(rng.exponential(1 / lam, size=200))
dates1 = dates1[dates1 < T]
# méthode 2 : nombre de Poisson puis dates uniformes
n = rng.poisson(lam * T)
dates2 = np.sort(rng.uniform(0, T, n))
print(f"méthode 1 : {dates1.size} arrivées | méthode 2 : {dates2.size}"
      f" | attendu : {lam * T:.0f}")

def intensite(h):
    """Arrivées par heure, h = heure de la journée (8 à 14 h)."""
    return np.where((h >= 8) & (h <= 14),
                    40 / 108 * (h - 8) ** 2 * (14 - h), 0.0)

lam_max = intensite(12.0)

def matinee(rng):
    n = rng.poisson(lam_max * 6)
    h = rng.uniform(8, 14, n)
    garde = rng.random(n) < intensite(h) / lam_max
    return np.sort(h[garde])

matinees = [matinee(rng) for _ in range(500)]
nb = np.array([m.size for m in matinees])
print(f"arrivées par matinée : moyenne {nb.mean():.2f},"
      f" variance {nb.var():.2f} (Poisson : égales à 40)")

fig, ax = plt.subplots(figsize=(6, 2.7))
ax.hist(np.concatenate(matinees), bins=48, range=(8, 14),
        weights=np.full(nb.sum(), 8 / 500), color="#257de0", alpha=0.7)
g = np.linspace(8, 14, 200)
ax.plot(g, intensite(g), color="#f47230")
ax.set_xlabel("heure")
ax.set_ylabel("arrivées par heure")

# Décomposition : chaque arrivée est un filet (0,35), une ligne (0,5)
# ou un casier (0,15) ; les comptages par type sont-ils indépendants ?
n_tot = rng.poisson(40, size=20_000)
filets = rng.binomial(n_tot, 0.35)
lignes = rng.binomial(n_tot - filets, 0.50 / 0.65)
print(f"filets : moyenne {filets.mean():.2f}, variance {filets.var():.2f}")
print(f"corrélation filets-lignes : {np.corrcoef(filets, lignes)[0, 1]:.4f}")

n_pas, T = 1000, 1.0
dt = T / n_pas
W = np.cumsum(np.sqrt(dt) * rng.standard_normal((5000, n_pas)), axis=1)
for t in [0.25, 0.5, 1.0]:
    k = int(t / dt) - 1
    print(f"t = {t:4.2f} : moyenne {W[:, k].mean():+.4f},"
          f" variance {W[:, k].var():.4f} (théorie {t})")

S0, mu_p, sig = 900.0, 0.04, 0.15
n_traj, n_jours = 20_000, 365
dt = 1 / n_jours
Z = rng.standard_normal((n_traj, n_jours))
logS = np.log(S0) + np.cumsum((mu_p - sig**2 / 2) * dt
                              + sig * np.sqrt(dt) * Z, axis=1)
S = np.exp(logS)
fin = S[:, -1]
print(f"prix moyen en fin d'année : {fin.mean():.1f}"
      f" (théorie {S0 * np.exp(mu_p):.1f})")
print(f"P(prix final > 1 050)        = {np.mean(fin > 1050):.3f}")
print(f"P(dépasse 1 050 dans l'année) = {np.mean(S.max(axis=1) > 1050):.3f}")

fig, ax = plt.subplots(figsize=(6.2, 2.8))
ax.plot(np.arange(1, n_jours + 1), S[:20].T, lw=0.7, alpha=0.8)
ax.axhline(1050, color="#333333", lw=1, ls="--")
ax.set_xlabel("jour")
ax.set_ylabel("FCFA par litre")

def gillespie_mm1(lam, mu, t_max, rng):
    t, x = 0.0, 0
    temps, etats = [0.0], [0]
    while t < t_max:
        a = lam + (mu if x > 0 else 0.0)
        t += rng.exponential(1 / a)
        x += 1 if rng.random() < lam / a else -1
        temps.append(t)
        etats.append(x)
    return np.array(temps), np.array(etats)

temps, etats = gillespie_mm1(12, 15, 5000, rng)   # 5 000 heures
duree = np.diff(temps)                  # durée passée dans chaque état
x = etats[:-1]
loi_temps = np.bincount(x, weights=duree) / duree.sum()
rho = 12 / 15
moy = np.sum(x * duree) / duree.sum()
print(f"nombre moyen au quai (moyenne temporelle) : {moy:.2f}"
      f" (théorie {rho / (1 - rho):.2f})")
print(f"proportion du temps quai vide : {loi_temps[0]:.3f}"
      f" (théorie {1 - rho:.3f})")
for k in range(1, 5):
    print(f"P(X = {k}) simulée {loi_temps[k]:.3f}"
          f" | théorie {(1 - rho) * rho**k:.3f}")

rhos = np.array([0.3, 0.5, 0.7, 0.8, 0.9, 0.95])
sim = []
for r in rhos:
    tt, ee = gillespie_mm1(15 * r, 15, 2000, rng)
    d = np.diff(tt)
    sim.append(np.sum(ee[:-1] * d) / d.sum())
g = np.linspace(0.05, 0.96, 200)
fig, ax = plt.subplots(figsize=(6, 2.8))
ax.plot(g, g / (1 - g), color="#f47230", label="théorie")
ax.plot(rhos, sim, "o", ms=5, label="simulation")
ax.set_xlabel("taux d'occupation rho")
ax.set_ylabel("pirogues au quai")
ax.legend()
