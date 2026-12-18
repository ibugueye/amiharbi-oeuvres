"""Chapitre 20 - Modèles à agents et dynamique des populations
Statistiques et simulation avec Python - Amiharbi Gueye"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.integrate import solve_ivp

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

r, K, q = 0.4, 10_000.0, 0.0001          # K en tonnes
E_rmd = r / (2 * q)                      # effort qui donne B = K/2
print(f"rendement maximal durable : {r * K / 4:.0f} t/an"
      f" pour un effort de {E_rmd:.0f} sorties/an")

def trajectoire(E, B0=K, annees=50):
    B = np.empty(annees + 1)
    C = np.empty(annees)
    B[0] = B0
    for t in range(annees):
        C[t] = min(q * E * B[t], B[t])
        B[t + 1] = max(B[t] + r * B[t] * (1 - B[t] / K) - C[t], 0.0)
    return B, C

fig, ax = plt.subplots(figsize=(6, 2.8))
for mult in [0.5, 1.0, 1.5, 1.9]:
    B, C = trajectoire(mult * E_rmd)
    ax.plot(100 * B / K, label=f"{mult} x effort RMD")
    print(f"effort {mult:3.1f} x RMD : biomasse finale {B[-1] / K:5.1%}"
          f" de K, captures finales {C[-1]:5.0f} t/an")
ax.set_xlabel("années")
ax.set_ylabel("biomasse (% de K)")
ax.legend(fontsize=8)

def simule_gestion(politique, sigma, rng, annees=50, n_sim=5000):
    B = np.full(n_sim, K / 2)
    effondre = np.zeros(n_sim, dtype=bool)
    captures = np.zeros(n_sim)
    for t in range(annees):
        if politique == "quota":
            C = np.minimum(r * K / 4, B)
        else:
            C = q * E_rmd * B
        choc = np.exp(rng.normal(-sigma**2 / 2, sigma, n_sim))
        B = np.maximum(B + r * B * (1 - B / K) * choc - C, 0.0)
        effondre |= B < 0.1 * K
        captures += C
    return effondre.mean(), captures.mean() / annees

print(f"{'bruit':>6s} {'politique':>10s} {'P(effondrement)':>16s}"
      f" {'captures moy.':>14s}")
for sigma in [0.1, 0.3, 0.5]:
    for pol in ["quota", "effort"]:
        p, c = simule_gestion(pol, sigma, rng)
        print(f"{sigma:6.1f} {pol:>10s} {p:16.3f} {c:12.0f} t")

A = np.array([60.0, 110.0])       # prise potentielle (kg) : côte, large
H = np.array([15.0, 12.0])        # sensibilité à l'encombrement
COUT = np.array([5.0, 25.0])      # carburant, en équivalent kg

def gain_zone(n):
    return A / (1 + n / H) - COUT

def simule_agents(n_pecheurs, jours, rng, alpha=0.1, beta=0.15):
    V = np.full((n_pecheurs, 2), 30.0)
    hist = np.zeros(jours)
    for j in range(jours):
        logits = beta * V
        p_large = 1 / (1 + np.exp(logits[:, 0] - logits[:, 1]))
        zone = (rng.random(n_pecheurs) < p_large).astype(int)
        n = np.bincount(zone, minlength=2)
        prise = gain_zone(n)[zone] * np.exp(rng.normal(0, 0.3, n_pecheurs))
        idx = np.arange(n_pecheurs)
        V[idx, zone] = (1 - alpha) * V[idx, zone] + alpha * prise
        hist[j] = n[1]
    return hist

hist = simule_agents(40, 300, rng)
print(f"pirogues au large (moyenne des 100 derniers jours) :"
      f" {hist[-100:].mean():.1f} sur 40")

# équilibre « idéal » : la répartition qui égalise les gains des zones
for n_large in range(41):
    g = gain_zone(np.array([40 - n_large, n_large]))
    if g[1] < g[0]:
        print(f"équilibre théorique : environ {n_large - 1} à {n_large}"
              " pirogues au large")
        break

fig, ax = plt.subplots(figsize=(6, 2.7))
ax.plot(hist, lw=0.9)
ax.axhline(hist[-100:].mean(), color="#333333", lw=0.8, ls="--")
ax.set_xlabel("jour")
ax.set_ylabel("pirogues au large")

N, beta_sir, gamma_sir = 3000, 0.30, 0.15     # R0 = 2, malade 6,7 jours
def sir(t, y):
    S, I, R = y
    inf = beta_sir * S * I / N
    return [-inf, inf - gamma_sir * I, gamma_sir * I]

sol = solve_ivp(sir, (0, 200), [N - 5, 5, 0], t_eval=np.arange(201))
print(f"R0 = {beta_sir / gamma_sir:.1f} | taille finale (EDO) :"
      f" {sol.y[2, -1] / N:.1%} de la population"
      f" | pic le jour {sol.t[np.argmax(sol.y[1])]:.0f}")

def epidemie_agents(n_conc, taille_moy, p_c, n_contacts, p_v, gamma, rng,
                    vaccines=0.0, jours=200, n_init=5):
    tailles = 1 + rng.poisson(taille_moy - 1, n_conc)
    conc = np.repeat(np.arange(n_conc), tailles)          # concession
    n = conc.size
    etat = np.zeros(n, dtype=int)                         # 0 S, 1 I, 2 R
    etat[rng.random(n) < vaccines] = 2
    etat[rng.choice(np.flatnonzero(etat == 0), n_init, replace=False)] = 1
    courbe = []
    for _ in range(jours):
        inf = np.flatnonzero(etat == 1)
        if inf.size == 0:
            break
        nouveaux = np.zeros(n, dtype=bool)
        # transmission dans la concession
        pression = np.bincount(conc[inf], minlength=n_conc)
        p_inf_c = 1 - (1 - p_c) ** pression[conc]
        nouveaux |= (etat == 0) & (rng.random(n) < p_inf_c)
        # transmission au village
        cibles = rng.integers(0, n, size=(inf.size, n_contacts))
        touches = cibles[rng.random(cibles.shape) < p_v]
        nouveaux[touches[etat[touches] == 0]] = True
        guerit = (etat == 1) & (rng.random(n) < gamma)
        etat[guerit] = 2
        etat[nouveaux] = 1
        courbe.append((etat == 1).sum())
    attaque = (etat == 2).mean() - vaccines
    return np.array(courbe), attaque, n

# même R0 = 2 : 1 contamination en concession + 1 au village en moyenne
taille = 8
p_c = 1.0 * gamma_sir / (taille - 1)
p_v = 1.0 * gamma_sir / 10
courbe, attaque, n = epidemie_agents(375, taille, p_c, 10, p_v, gamma_sir,
                                     rng)
print(f"{n} habitants, taux d'attaque (agents) : {attaque:.1%}")

fig, ax = plt.subplots(figsize=(6, 2.8))
ax.plot(sol.t, sol.y[1], color="#333333", lw=2, label="SIR (EDO)")
attaques = []
for k in range(10):
    c, a, nn = epidemie_agents(375, taille, p_c, 10, p_v, gamma_sir, rng)
    attaques.append(a)
    ax.plot(c * N / nn, color="#257de0", lw=0.8, alpha=0.6)
ax.set_xlabel("jours")
ax.set_ylabel("infectés (pour 3 000 hab.)")
ax.legend()
print(f"taux d'attaque sur 10 simulations : min {min(attaques):.1%},"
      f" max {max(attaques):.1%}")

couvertures = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
moy = []
for v in couvertures:
    a = [epidemie_agents(375, taille, p_c, 10, p_v, gamma_sir, rng,
                         vaccines=v)[1] / (1 - v) for _ in range(20)]
    moy.append(np.mean(a))
    print(f"vaccinés {v:4.0%} : taux d'attaque des non-vaccinés"
          f" {np.mean(a):5.1%}")
fig, ax = plt.subplots(figsize=(6, 2.6))
ax.plot(couvertures, moy, "o-")
ax.set_xlabel("couverture vaccinale")
ax.set_ylabel("taux d'attaque")
ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
