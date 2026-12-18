"""Chapitre 9 - Bootstrap et tests de permutation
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

x = rng.choice(ligne["prise_kg"], 40, replace=False)
B = 10_000
idx = rng.integers(0, x.size, size=(B, x.size))   # B rééchantillons
medianes = np.median(x[idx], axis=1)

print(f"médiane observée         : {np.median(x):.1f} kg")
print(f"erreur standard bootstrap : {medianes.std(ddof=1):.2f} kg")
bas, haut = np.quantile(medianes, [0.025, 0.975])
print(f"IC 95 % percentile       : [{bas:.1f} ; {haut:.1f}] kg")
print(f"vraie médiane (population): {ligne['prise_kg'].median():.1f} kg")

moyennes = x[idx].mean(axis=1)
fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.6))
axes[0].hist(medianes, bins=60, color="#257de0")
axes[0].set_title("médiane", loc="left")
axes[1].hist(moyennes, bins=60, color="#00b894")
axes[1].set_title("moyenne", loc="left")
for ax in axes:
    ax.set_xlabel("kg")
    ax.set_yticks([])
print(f"moyenne : ES bootstrap {moyennes.std(ddof=1):.2f}"
      f" | ES théorique s/sqrt(n) {x.std(ddof=1) / np.sqrt(40):.2f}")

for methode in ["percentile", "basic", "BCa"]:
    r = stats.bootstrap((x,), np.mean, n_resamples=9999,
                        method=methode, random_state=rng)
    ci = r.confidence_interval
    print(f"{methode:10s}: [{ci.low:.2f} ; {ci.high:.2f}]")
t = stats.t.interval(0.95, 39, loc=x.mean(), scale=stats.sem(x))
print(f"{'Student':10s}: [{t[0]:.2f} ; {t[1]:.2f}]")

loi = stats.lognorm(0.55, scale=40)
mu = loi.mean()

def couvertures(n, R=2000):
    ok = {"Student": 0, "percentile": 0, "BCa": 0}
    for _ in range(R):
        e = loi.rvs(n, random_state=rng)
        a, b = stats.t.interval(0.95, n - 1, loc=e.mean(),
                                scale=stats.sem(e))
        ok["Student"] += a <= mu <= b
        for m in ["percentile", "BCa"]:
            ci = stats.bootstrap((e,), np.mean, n_resamples=999,
                                 method=m, random_state=rng,
                                 vectorized=True).confidence_interval
            ok[m] += ci.low <= mu <= ci.high
    return {k: v / R for k, v in ok.items()}

print(f"{'n':>4s} {'Student':>8s} {'percentile':>11s} {'BCa':>6s}")
for n in [10, 20, 40]:
    c = couvertures(n)
    print(f"{n:4d} {c['Student']:8.3f} {c['percentile']:11.3f}"
          f" {c['BCa']:6.3f}")

ech = deb.sample(60, random_state=7)
prise, prix = ech["prise_kg"].to_numpy(), ech["prix_kg"].to_numpy()

def prix_pondere(prise, prix, axis=-1):
    return (prise * prix).sum(axis=axis) / prise.sum(axis=axis)

r = stats.bootstrap((prise, prix), prix_pondere, paired=True,
                    vectorized=True, n_resamples=9999,
                    random_state=rng)
vrai = np.average(deb["prix_kg"], weights=deb["prise_kg"])
print(f"estimation : {prix_pondere(prise, prix):.0f} FCFA/kg")
print(f"IC 95 % BCa : [{r.confidence_interval.low:.0f} ;"
      f" {r.confidence_interval.high:.0f}]")
print(f"valeur sur l'année entière : {vrai:.0f} FCFA/kg")

# Le quantile à 90 % des prises à la ligne, et la corrélation
# entre le nombre de sorties d'un jour et son tonnage (40 jours tirés)
q90 = stats.bootstrap((x,), lambda v, axis: np.quantile(v, 0.9,
                      axis=axis), n_resamples=9999, random_state=rng)
print(f"quantile 90 % : {np.quantile(x, 0.9):.1f} kg, IC 95 % "
      f"[{q90.confidence_interval.low:.1f} ;"
      f" {q90.confidence_interval.high:.1f}]")

jours = deb.groupby("date").agg(sorties=("pirogue", "size"),
                                tonnes=("prise_kg", "sum"))
j = jours.sample(40, random_state=3)
cor = stats.bootstrap((j["sorties"].to_numpy(), j["tonnes"].to_numpy()),
                      lambda a, b, axis: stats.pearsonr(a, b,
                                                        axis=axis)[0],
                      paired=True, vectorized=True, n_resamples=9999,
                      random_state=rng)
print(f"corrélation   : {stats.pearsonr(j['sorties'], j['tonnes'])[0]:.3f},"
      f" IC 95 % [{cor.confidence_interval.low:.3f} ;"
      f" {cor.confidence_interval.high:.3f}]")

tirage = np.random.default_rng(21)      # générateur propre à l'exemple
fev = tirage.choice(ligne.loc[ligne["mois"] == 2, "prise_kg"], 40,
                    replace=False)
aou = tirage.choice(ligne.loc[ligne["mois"] == 8, "prise_kg"], 40,
                    replace=False)

def rapport_medianes(a, b, axis=-1):
    return np.median(a, axis=axis) / np.median(b, axis=axis)

r = stats.bootstrap((fev, aou), rapport_medianes, vectorized=True,
                    n_resamples=9999, random_state=rng)
print(f"rapport des médianes : {rapport_medianes(fev, aou):.2f}")
print(f"IC 95 % BCa : [{r.confidence_interval.low:.2f} ;"
      f" {r.confidence_interval.high:.2f}]   (valeur simulée : 1,30)")

tout = np.concatenate([fev, aou])
obs = fev.mean() - aou.mean()
P = 20_000
diff = np.empty(P)
for k in range(P):
    perm = rng.permutation(tout)
    diff[k] = perm[:40].mean() - perm[40:].mean()
p_perm = (1 + np.sum(np.abs(diff) >= abs(obs))) / (P + 1)
print(f"différence observée : {obs:.2f} kg")
print(f"valeur p (permutation, bilatérale) : {p_perm:.4f}")

fig, ax = plt.subplots(figsize=(6, 2.6))
ax.hist(diff, bins=80, color="#257de0")
ax.axvline(obs, color="#f47230", lw=1.5)
ax.set_xlabel("différence des moyennes (kg)")
ax.set_yticks([])

def diff_moyennes(a, b, axis=-1):
    return a.mean(axis=axis) - b.mean(axis=axis)

r = stats.permutation_test((fev, aou), diff_moyennes, vectorized=True,
                           n_resamples=20_000, random_state=rng)
print(f"permutation_test : p = {r.pvalue:.4f}")
print(f"Welch            : p = "
      f"{stats.ttest_ind(fev, aou, equal_var=False).pvalue:.4f}")

def correlation(a, b, axis=-1):
    return stats.pearsonr(a, b, axis=axis)[0]

# Équipage et prise sont-ils liés ? (40 sorties au filet)
f = deb[deb["engin"] == "filet"].sample(40, random_state=11)
r = stats.permutation_test((f["equipage"].to_numpy(),
                            f["prise_kg"].to_numpy()), correlation,
                           permutation_type="pairings", vectorized=True,
                           n_resamples=9999, random_state=rng)
print(f"corrélation équipage-prise : {r.statistic:.3f},"
      f" p = {r.pvalue:.3f}")

# Le bootstrap du maximum : une illustration de l'échec
e = loi.rvs(100, random_state=rng)
idx = rng.integers(0, 100, size=(10_000, 100))
maxi = e[idx].max(axis=1)
print(f"maximum observé : {e.max():.1f} kg")
print(f"part des rééchantillons dont le max = max observé : "
      f"{np.mean(maxi == e.max()):.3f}")
