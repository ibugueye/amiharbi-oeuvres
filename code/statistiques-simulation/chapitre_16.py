"""Chapitre 16 - Chaînes de Markov et méthodes MCMC
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

pd.set_option("display.width", 78)
np.set_printoptions(precision=4, suppress=True)
rng = np.random.default_rng(2026)

etats = ["calme", "agitée", "tempête"]
P = np.array([[0.85, 0.13, 0.02],
              [0.40, 0.50, 0.10],
              [0.30, 0.40, 0.30]])
print(pd.DataFrame(P, index=etats, columns=etats))

def simule_chaine(P, x0, n, rng):
    x = np.empty(n, dtype=int)
    x[0] = x0
    cumul = np.cumsum(P, axis=1)
    u = rng.random(n)
    for t in range(1, n):
        x[t] = np.searchsorted(cumul[x[t - 1]], u[t])
    return x

x = simule_chaine(P, 0, 100_000, rng)
print("fréquences simulées :",
      np.bincount(x, minlength=3) / x.size)

valeurs, vecteurs = np.linalg.eig(P.T)
pi = np.real(vecteurs[:, np.argmin(np.abs(valeurs - 1))])
pi = pi / pi.sum()
print("loi stationnaire :", pi)
for n in [1, 3, 10, 30]:
    print(f"P^{n:<2d} ligne 'calme' :",
          np.linalg.matrix_power(P, n)[0])

def durees(x, etat):
    d, n = [], 0
    for v in x:
        if v == etat:
            n += 1
        elif n > 0:
            d.append(n)
            n = 0
    return np.array(d)

for i, nom in enumerate(etats):
    d = durees(x, i)
    print(f"{nom:8s}: durée moyenne simulée {d.mean():.2f} jours"
          f" | théorie {1 / (1 - P[i, i]):.2f}")

x = np.array([22.5, 31.0, 18.4, 40.2, 27.8, 55.1, 24.0, 35.6, 19.9, 29.3,
              46.8, 26.1])
ly = np.log(x)

LOG_RAC_2PI = 0.5 * np.log(2 * np.pi)

def log_normale(v, m, s):
    """Log-densité de la loi normale (écrite à la main, plus rapide)."""
    return -0.5 * ((v - m) / s) ** 2 - np.log(s) - LOG_RAC_2PI

def log_post(theta):
    mu, log_s = theta
    s = np.exp(log_s)
    return (log_normale(mu, 3.7, 0.3)                     # a priori mu
            + log_normale(np.log(s), np.log(0.55), 0.3)   # a priori sigma
            - log_s                                       # (log-normale)
            + log_normale(ly, mu, s).sum()                # vraisemblance
            + log_s)                       # jacobien de s = exp(log_s)

def metropolis(log_p, theta0, tau, n, rng):
    theta = np.array(theta0, dtype=float)
    lp = log_p(theta)
    chaine = np.empty((n, len(theta)))
    acc = 0
    for t in range(n):
        prop = theta + tau * rng.standard_normal(len(theta))
        lp_prop = log_p(prop)
        if np.log(rng.random()) < lp_prop - lp:
            theta, lp = prop, lp_prop
            acc += 1
        chaine[t] = theta
    return chaine, acc / n

chaine, taux = metropolis(log_post, [3.0, 0.0], tau=0.15, n=20_000,
                          rng=rng)
print(f"taux d'acceptation : {taux:.2f}")

fig, axes = plt.subplots(2, 1, figsize=(6.2, 3.4), sharex=True)
axes[0].plot(np.exp(chaine[:2000, 0]), lw=0.6)
axes[0].set_ylabel("médiane (kg)")
axes[1].plot(np.exp(chaine[:2000, 1]), lw=0.6, color="#00b894")
axes[1].set_ylabel("sigma")
axes[1].set_xlabel("itération")
fig.tight_layout()

garde = chaine[2000:]
med = np.exp(garde[:, 0])
print(f"médiane : moyenne a posteriori {med.mean():.1f} kg,"
      f" IC 95 % [{np.quantile(med, 0.025):.1f} ;"
      f" {np.quantile(med, 0.975):.1f}]")
print(f"sigma   : moyenne a posteriori {np.exp(garde[:, 1]).mean():.3f}")
print("(chapitre 13, sur grille : 31,3 kg, IC [24,9 ; 39,3])")

fig, axes = plt.subplots(3, 1, figsize=(6.2, 4), sharex=True)
for ax, tau in zip(axes, [0.01, 0.15, 2.0]):
    c, t = metropolis(log_post, [3.4, -0.6], tau, 3000, rng)
    ax.plot(c[:, 0], lw=0.6)
    ax.set_title(f"tau = {tau} : acceptation {t:.0%}", loc="left",
                 fontsize=9)
axes[-1].set_xlabel("itération")
fig.tight_layout()

def ess(v):
    v = v - v.mean()
    n = v.size
    ac = np.correlate(v, v, mode="full")[n - 1:] / (v.var() * n)
    somme = 0.0
    for k in range(1, n):
        if ac[k] < 0.05:
            break
        somme += ac[k]
    return n / (1 + 2 * somme)

for tau in [0.01, 0.15, 2.0]:
    c, t = metropolis(log_post, [3.4, -0.6], tau, 20_000, rng)
    print(f"tau = {tau:4} : acceptation {t:.2f},"
          f" ESS de mu {ess(c[2000:, 0]):7.0f} sur 18 000")

def r_hat(chaines):
    """chaines : tableau (m chaînes, n itérations)."""
    m, n = chaines.shape
    B = n * chaines.mean(axis=1).var(ddof=1)
    W = chaines.var(axis=1, ddof=1).mean()
    var_plus = (n - 1) / n * W + B / n
    return np.sqrt(var_plus / W)

departs = [[2.5, -1.5], [4.5, 0.5], [3.0, 0.3], [4.0, -1.0]]
chaines = np.array([metropolis(log_post, d, 0.15, 10_000, rng)[0]
                    for d in departs])
for j, nom in enumerate(["mu", "log sigma"]):
    print(f"R-hat {nom:9s} : sans chauffe {r_hat(chaines[:, :, j]):.3f}"
          f" | après chauffe {r_hat(chaines[:, 2000:, j]):.4f}")

def gibbs(y, n_iter, rng, m0=3.7, s0=0.3, a=4.0, b=1.2):
    n = y.size
    mu, tau = y.mean(), 1 / y.var()
    sortie = np.empty((n_iter, 2))
    for t in range(n_iter):
        prec = 1 / s0**2 + n * tau
        moy = (m0 / s0**2 + tau * y.sum()) / prec
        mu = rng.normal(moy, 1 / np.sqrt(prec))
        tau = rng.gamma(a + n / 2, 1 / (b + 0.5 * np.sum((y - mu) ** 2)))
        sortie[t] = mu, 1 / np.sqrt(tau)
    return sortie

g = gibbs(ly, 20_000, rng)[1000:]
med_g = np.exp(g[:, 0])
print(f"Gibbs : médiane {med_g.mean():.1f} kg, IC 95 %"
      f" [{np.quantile(med_g, 0.025):.1f} ; {np.quantile(med_g, 0.975):.1f}],"
      f" sigma {g[:, 1].mean():.3f}")
print(f"ESS de mu : {ess(g[:, 0]):.0f} sur {len(g)}")
