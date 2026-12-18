"""Chapitre 18 - Simulation à événements discrets
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import simpy

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)
print("SimPy", simpy.__version__)

def pirogue(env, nom, quai, duree):
    arrivee = env.now
    with quai.request() as demande:
        yield demande                         # attendre une équipe libre
        attente = env.now - arrivee
        yield env.timeout(duree)              # décharger
    print(f"{nom} : arrivée {arrivee:4.1f}, attente {attente:4.1f},"
          f" départ {env.now:4.1f}")

env = simpy.Environment()
quai = simpy.Resource(env, capacity=1)
def arrive(env, t, nom, duree):
    yield env.timeout(t)                      # attendre l'heure d'arrivée
    yield env.process(pirogue(env, nom, quai, duree))

for k, (t, d) in enumerate([(0, 5), (1, 3), (2, 4), (12, 2)]):
    env.process(arrive(env, t, f"P{k}", d))
env.run()

def mm1(lam, mu, duree, rng):
    env = simpy.Environment()
    serveur = simpy.Resource(env, capacity=1)
    attentes = []

    def client(env):
        t0 = env.now
        with serveur.request() as req:
            yield req
            attentes.append(env.now - t0)
            yield env.timeout(rng.exponential(1 / mu))

    def arrivees(env):
        while True:
            yield env.timeout(rng.exponential(1 / lam))
            env.process(client(env))

    env.process(arrivees(env))
    env.run(until=duree)
    return np.array(attentes)

lam, mu = 12.0, 15.0                     # par heure
w = mm1(lam, mu, 20_000, rng)
print(f"attente moyenne simulée : {60 * w.mean():.2f} min"
      f" | théorie : {60 * (lam / mu) / (mu - lam):.2f} min"
      f" | {w.size} pirogues")

TYPES = np.array(["filet", "ligne", "casier"])
P_TYPES = [0.35, 0.50, 0.15]
MEDIANE = {"filet": 25.0, "ligne": 10.0, "casier": 10.0}     # minutes


def intensite(h):
    """Retours de pirogues par heure (h en heures depuis 8 h)."""
    return 40 / 108 * h**2 * (6 - h) if 0 <= h <= 6 else 0.0


def arrivees_matinee(rng):
    """Dates d'arrivée (en minutes depuis 8 h) par amincissement."""
    lam_max = intensite(4.0)
    n = rng.poisson(lam_max * 6)
    h = np.sort(rng.uniform(0, 6, n))
    garde = rng.random(n) < np.array([intensite(v) for v in h]) / lam_max
    return 60 * h[garde]


def simule_quai(equipes, rng, priorite=False):
    env = simpy.Environment()
    quai = (simpy.PriorityResource(env, capacity=equipes) if priorite
            else simpy.Resource(env, capacity=equipes))
    lignes = []

    def pirogue(env, type_, duree):
        t0 = env.now
        prio = 0 if type_ == "ligne" else 1
        req = quai.request(priority=prio) if priorite else quai.request()
        with req:
            yield req
            debut = env.now
            yield env.timeout(duree)
        lignes.append((t0, type_, debut - t0, env.now))

    def generateur(env):
        dates = arrivees_matinee(rng)
        types = rng.choice(TYPES, size=dates.size, p=P_TYPES)
        precedent = 0.0
        for t, ty in zip(dates, types):
            yield env.timeout(t - precedent)
            precedent = t
            duree = MEDIANE[ty] * np.exp(rng.normal(0, 0.4))
            env.process(pirogue(env, ty, duree))

    env.process(generateur(env))
    env.run()
    return pd.DataFrame(lignes, columns=["arrivee", "type", "attente",
                                         "fin"])

m = simule_quai(2, np.random.default_rng(7))
print(f"{len(m)} pirogues, attente moyenne {m['attente'].mean():.1f} min,"
      f" maximale {m['attente'].max():.1f} min")
fin = 8 * 60 + m["fin"].max()
print(f"dernier déchargement terminé à {int(fin // 60)} h"
      f" {int(fin % 60):02d}")

# nombre de pirogues en attente au cours du temps
ev = sorted([(a, +1) for a in m["arrivee"]]
            + [(a + w, -1) for a, w in zip(m["arrivee"], m["attente"])])
t_ev = [8 + e[0] / 60 for e in ev]
file = np.cumsum([e[1] for e in ev])

fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.8))
for ty, c in zip(TYPES, ["#257de0", "#f47230", "#00b894"]):
    s = m[m["type"] == ty]
    axes[0].scatter(8 + s["arrivee"] / 60, s["attente"], s=10, color=c,
                    label=ty)
axes[0].set_xlabel("heure d'arrivée")
axes[0].set_ylabel("attente (min)")
axes[0].legend(fontsize=7)
axes[1].step(t_ev, file, where="post")
axes[1].set_xlabel("heure")
axes[1].set_ylabel("pirogues en attente")
fig.tight_layout()

def indicateurs(m):
    return {"attente_moy": m["attente"].mean(),
            "plus_30min": (m["attente"] > 30).mean(),
            "attente_ligne": m.loc[m["type"] == "ligne", "attente"].mean(),
            "attente_filet": m.loc[m["type"] == "filet", "attente"].mean(),
            "fin_h": 8 + m["fin"].max() / 60}

scenarios = {"2 équipes": (2, False), "2 équipes + priorité": (2, True),
             "3 équipes": (3, False)}
R = 300
res = []
for nom, (c, prio) in scenarios.items():
    for r in range(R):
        ind = indicateurs(simule_quai(c, np.random.default_rng(10_000 + r),
                                      priorite=prio))
        res.append({"scénario": nom, "rep": r, **ind})
res = pd.DataFrame(res)

def moy_ic(v):
    m, e = v.mean(), 1.96 * v.std(ddof=1) / np.sqrt(v.size)
    return f"{m:6.1f} ± {e:4.1f}"

tab = res.groupby("scénario", sort=False).agg(
    attente=("attente_moy", moy_ic),
    ligne=("attente_ligne", moy_ic),
    filet=("attente_filet", moy_ic))
tab["> 30 min"] = res.groupby("scénario", sort=False)["plus_30min"] \
    .mean().map("{:.1%}".format)
print(tab)
print("(attentes en minutes, moyenne ± demi-largeur de l'IC à 95 %)")

fig, ax = plt.subplots(figsize=(6, 2.6))
donnees = [res.loc[res["scénario"] == s, "attente_moy"] for s in scenarios]
ax.boxplot(donnees, orientation="horizontal", widths=0.5,
           flierprops=dict(marker=".", markersize=3))
ax.set_yticks([1, 2, 3], list(scenarios))
ax.set_xlabel("attente moyenne de la matinée (min)")
ax.invert_yaxis()

a2 = res.loc[res["scénario"] == "2 équipes", "attente_moy"].to_numpy()
a3 = res.loc[res["scénario"] == "3 équipes", "attente_moy"].to_numpy()
d = a2 - a3
print(f"gain moyen d'une 3e équipe : {d.mean():.1f} min"
      f" ± {1.96 * d.std(ddof=1) / np.sqrt(R):.1f}")
print(f"écart-type de la différence : {d.std(ddof=1):.1f} min"
      f" | des attentes isolées : {a2.std(ddof=1):.1f} et"
      f" {a3.std(ddof=1):.1f} min")
print(f"matinées où la 3e équipe réduit l'attente : {np.mean(d > 0):.0%}")

def simule_navettes(n_navettes, lam_h, rng, duree_h=3.0, cap=20,
                    delai=15.0, traversee=12.0):
    env = simpy.Environment()
    plage = simpy.Store(env)              # passagers en attente
    attentes = []

    def arrivees(env):
        while env.now < duree_h * 60:
            yield env.timeout(rng.exponential(60 / lam_h))
            yield plage.put(env.now)

    def navette(env):
        while True:
            premier = yield plage.get()   # attendre un premier passager
            bord, t_premier = [premier], env.now
            while len(bord) < cap:
                reste = delai - (env.now - t_premier)
                if reste <= 0:
                    break
                g = plage.get()
                r = yield g | env.timeout(reste)
                if g in r:
                    bord.append(r[g])
                else:
                    g.cancel()
                    break
            attentes.extend(env.now - np.array(bord))
            yield env.timeout(traversee)

    env.process(arrivees(env))
    for _ in range(n_navettes):
        env.process(navette(env))
    env.run(until=duree_h * 60 + 120)
    return np.array(attentes)

for lam_h in [90, 150]:
    for n in [1, 2]:
        w = np.concatenate([simule_navettes(n, lam_h,
                                            np.random.default_rng(500 + r))
                            for r in range(100)])
        print(f"{lam_h} visiteurs/h, {n} navette(s) : moyenne"
              f" {w.mean():5.1f} min | 90 % < {np.quantile(w, 0.9):5.1f} min")
