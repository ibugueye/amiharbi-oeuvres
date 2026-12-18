"""Chapitre 13 - La statistique bayésienne
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

a, b = 2, 18                 # a priori : environ 10 %, poids de 20 prêts
k, n = 2, 40                 # données du groupement
post = stats.beta(a + k, b + n - k)
print(f"a priori      : moyenne {a / (a + b):.3f}")
print(f"a posteriori  : Beta({a + k}, {b + n - k}),"
      f" moyenne {post.mean():.3f}, médiane {post.median():.3f}")
bas, haut = post.interval(0.95)
print(f"intervalle de crédibilité à 95 % : [{bas:.3f} ; {haut:.3f}]")
print(f"P(taux > 10 %) = {post.sf(0.10):.3f}")
print(f"P(taux < 5 %)  = {post.cdf(0.05):.3f}")

g = np.linspace(0, 0.35, 500)
vrais = stats.binom.pmf(k, n, g)
vrais = vrais / np.trapezoid(vrais, g)
fig, ax = plt.subplots(figsize=(6, 2.8))
ax.plot(g, stats.beta(a, b).pdf(g), color="#9a9a9a", ls="--",
        label="a priori")
ax.plot(g, vrais, color="#f47230", label="vraisemblance")
ax.plot(g, post.pdf(g), color="#257de0", lw=2, label="a posteriori")
ax.set_xlabel("taux de défaut p")
ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
ax.set_yticks([])
ax.legend()

issues = np.array([0] * 38 + [1] * 2)
rng.shuffle(issues)
aa, bb = a, b
for y in issues:
    aa, bb = aa + y, bb + 1 - y
print(f"séquentiel : Beta({aa}, {bb})  -> identique à Beta({a + k},"
      f" {b + n - k})")

priors = {"uniforme Beta(1,1)": (1, 1), "Beta(2,18)": (2, 18),
          "fort Beta(20,180)": (20, 180)}
fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.7), sharey=False)
for ax, (kk, nn) in zip(axes, [(2, 40), (20, 400)]):
    for (nom, (a0, b0)), c in zip(priors.items(),
                                  ["#9a9a9a", "#257de0", "#f47230"]):
        ax.plot(g, stats.beta(a0 + kk, b0 + nn - kk).pdf(g), color=c,
                label=nom)
    ax.set_title(f"{kk} défauts sur {nn} prêts", loc="left", fontsize=9)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_yticks([])
axes[0].legend(fontsize=7)
for (nom, (a0, b0)) in priors.items():
    m40 = (a0 + 2) / (a0 + b0 + 40)
    m400 = (a0 + 20) / (a0 + b0 + 400)
    print(f"{nom:20s} moyenne a posteriori : n=40 -> {m40:.3f},"
          f" n=400 -> {m400:.3f}")

pannes = np.array([3, 1, 0, 2, 1, 4, 1, 2])
alpha, beta_ = 3.0, 2.0          # a priori : moyenne 1,5 panne par an
post_l = stats.gamma(a=alpha + pannes.sum(),
                     scale=1 / (beta_ + pannes.size))
print(f"moyenne observée : {pannes.mean():.2f} panne par an")
lo, hi = post_l.interval(0.95)
print(f"a posteriori : moyenne {post_l.mean():.3f},"
      f" IC crédible 95 % [{lo:.3f} ; {hi:.3f}]")
print(f"P(lambda > 1,5) = {post_l.sf(1.5):.3f}")

lam = post_l.rvs(100_000, random_state=rng)
futur = rng.poisson(lam * 10)            # pannes de 10 pirogues
print(f"pannes attendues pour 10 pirogues : {futur.mean():.1f}")
print(f"quantile à 95 % : {np.quantile(futur, 0.95):.0f} pannes")
naif = stats.poisson(pannes.mean() * 10)
print(f"quantile à 95 % si l'on ignore l'incertitude sur lambda :"
      f" {naif.ppf(0.95):.0f}")

x = np.array([22.5, 31.0, 18.4, 40.2, 27.8, 55.1, 24.0, 35.6, 19.9, 29.3,
              46.8, 26.1])
ly = np.log(x)

mus = np.linspace(2.6, 4.4, 300)
sigmas = np.linspace(0.15, 1.2, 300)
M, S = np.meshgrid(mus, sigmas, indexing="ij")
log_prior = (stats.norm(3.7, 0.3).logpdf(M)
             + stats.lognorm(0.3, scale=0.55).logpdf(S))
log_vrais = stats.norm(M[..., None], S[..., None]).logpdf(ly).sum(axis=-1)
log_post = log_prior + log_vrais
post_grille = np.exp(log_post - log_post.max())
post_grille /= post_grille.sum()

p_mu = post_grille.sum(axis=1)               # loi marginale de mu
med = np.exp(mus)
cum = np.cumsum(p_mu)
print(f"médiane observée des 12 sorties : {np.median(x):.1f} kg")
print(f"médiane de la pirogue, moyenne a posteriori :"
      f" {np.sum(p_mu * med):.1f} kg")
print(f"intervalle crédible 95 % : [{med[np.searchsorted(cum, 0.025)]:.1f}"
      f" ; {med[np.searchsorted(cum, 0.975)]:.1f}] kg")

idx = rng.choice(post_grille.size, size=100_000, p=post_grille.ravel())
mu_t, sg_t = M.ravel()[idx], S.ravel()[idx]
prochaine = np.exp(rng.normal(mu_t, sg_t))
print(f"P(prochaine sortie > 100 kg) = {np.mean(prochaine > 100):.4f}")
print(f"prise prédite : médiane {np.median(prochaine):.1f} kg,"
      f" intervalle 90 % [{np.quantile(prochaine, 0.05):.1f} ;"
      f" {np.quantile(prochaine, 0.95):.1f}]")

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.8))
axes[0].contourf(np.exp(M), S, post_grille, levels=12, cmap="Blues")
axes[0].set_xlabel("médiane exp(mu) (kg)")
axes[0].set_ylabel("sigma")
axes[0].set_xlim(15, 50)
axes[0].set_ylim(0.15, 0.9)
axes[1].hist(prochaine, bins=120, range=(0, 150), color="#00b894")
axes[1].axvline(100, color="#f47230", lw=1)
axes[1].set_xlabel("prochaine prise (kg)")
axes[1].set_yticks([])
fig.tight_layout()

def couverture_bayes(n_pret=40, R=20_000):
    p_vrai = stats.beta(2, 18).rvs(R, random_state=rng)   # groupements
    kk = rng.binomial(n_pret, p_vrai)
    bas, haut = stats.beta(2 + kk, 18 + n_pret - kk).interval(0.95)
    # intervalle de Wilson (fréquentiste)
    ph, z = kk / n_pret, 1.96
    c = (ph + z**2 / (2 * n_pret)) / (1 + z**2 / n_pret)
    m = z / (1 + z**2 / n_pret) * np.sqrt(ph * (1 - ph) / n_pret
                                          + z**2 / (4 * n_pret**2))
    return (np.mean((bas <= p_vrai) & (p_vrai <= haut)),
            np.mean((c - m <= p_vrai) & (p_vrai <= c + m)),
            np.mean(haut - bas), np.mean(2 * m))

cb, cw, lb, lw = couverture_bayes()
print(f"crédible (a priori juste) : couverture {cb:.3f}, largeur {lb:.3f}")
print(f"Wilson                   : couverture {cw:.3f}, largeur {lw:.3f}")
