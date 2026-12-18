"""Code du chapitre 09-decision - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

pd.set_option("display.width", 78)

from recommandation_kerjen import politiques_achat, cout

r = politiques_achat()
for c in ["reference", "optimale"]:
    r["cout_" + c] = cout(r[c], r["kg"], r["c_surplus"], r["c_manque"])
jours = r.groupby("date")[["cout_reference", "cout_optimale"]].sum()
jours["gain"] = jours["cout_reference"] - jours["cout_optimale"]
jours["semaine"] = jours.index.to_period("W")
semaines = jours.groupby("semaine")["gain"].sum()

rng = np.random.default_rng(9)
boot = np.array([rng.choice(semaines.to_numpy(), len(semaines)).sum()
                 for _ in range(5000)]) / 1e6
bas, haut = np.percentile(boot, [2.5, 97.5])
print(f"{len(semaines)} semaines, gain observé :"
      f" {semaines.sum() / 1e6:.1f} M FCFA")
print(f"intervalle de confiance à 95 % : [{bas:.1f} ; {haut:.1f}] M FCFA")
print(f"semaines où la nouvelle règle perd : {(semaines < 0).sum()}")

n = 100_000
gain_sem = rng.choice(boot, n)
application = rng.beta(8, 2, n)
degradation = rng.uniform(0.6, 1.0, n)
invest = rng.triangular(20, 30, 45, n)
fonctionnement = 12 * rng.uniform(1.2, 2.0, n)
net = 2 * gain_sem * application * degradation - invest - fonctionnement

q5, q50, q95 = np.percentile(net, [5, 50, 95])
print(f"gain net moyen, première année : {net.mean():5.1f} M FCFA")
print(f"médiane                        : {q50:5.1f} M FCFA")
print(f"scénario défavorable (5 %)     : {q5:5.1f} M FCFA")
print(f"scénario favorable (95 %)      : {q95:5.1f} M FCFA")
print(f"probabilité de perte           : {(net < 0).mean():.1%}")

fig, ax = plt.subplots(figsize=(5.4, 2.8))
ax.hist(net, bins=80, color="#3a6ea5")
ax.axvline(0, color="#333333", ls="--", lw=1)
ax.set_xlabel("gain net de la première année (M FCFA)")
ax.set_ylabel("scénarios")

base = dict(gain=np.median(boot), application=0.8, degradation=0.8,
            invest=30, fonctionnement=19.2)
variations = {"gain": (bas, haut), "application": (0.5, 0.95),
              "degradation": (0.6, 1.0), "invest": (45, 20),
              "fonctionnement": (24, 14.4)}

def net_annuel(h):
    return (2 * h["gain"] * h["application"] * h["degradation"]
            - h["invest"] - h["fonctionnement"])

print(f"cas central : {net_annuel(base):.1f} M FCFA")
for k, (v1, v2) in variations.items():
    lo = net_annuel({**base, k: v1})
    hi = net_annuel({**base, k: v2})
    print(f"{k:15s} {lo:6.1f} à {hi:6.1f}  (amplitude {hi - lo:5.1f})")

from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize

p_temoin = 19 / 144          # taux de départ des clients ciblés (ch. 8)
for efficacite in [0.3, 0.5]:
    p_traite = p_temoin * (1 - efficacite)
    h = proportion_effectsize(p_temoin, p_traite)
    n = NormalIndPower().solve_power(h, alpha=0.05, power=0.8)
    print(f"efficacité {efficacite:.0%} : {n:5.0f} clients par groupe")

vrai = jours["gain"].mean() / 1e3
sem = jours["semaine"].unique()
estimations = []
for _ in range(2000):
    traitees = rng.choice(sem, len(sem) // 2, replace=False)
    t = jours["semaine"].isin(traitees)
    est = (jours.loc[~t, "cout_reference"].mean()
           - jours.loc[t, "cout_optimale"].mean())
    estimations.append(est / 1e3)
estimations = np.array(estimations)
print(f"vrai gain moyen par jour : {vrai:.0f} milliers de FCFA")
print(f"estimation par alternance : {estimations.mean():.0f}"
      f" ± {estimations.std():.0f} (écart-type)")
print(f"tirages concluant à un gain positif : {(estimations > 0).mean():.1%}")

journal = pd.DataFrame([
    {"date": "2025-09-15", "decision": "investir outil d'achat",
     "hypothese_cle": "application 80 %", "a_verifier": "2026-01-15"},
    {"date": "2025-09-15", "decision": "visites, témoin 1/5",
     "hypothese_cle": "efficacité 20 %", "a_verifier": "2026-03-15"},
])
print(journal.to_string(index=False))

plt.show()
