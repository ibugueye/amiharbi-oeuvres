# ─────────────────────────────────────────────────────────────────
# Code 16 / Secteur 3 — Python 3
# [▶  Exemple]  Modèle de pricing dynamique avec élasticité
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  7 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from sklearn.linear_model import LinearRegression

# ─── Estimation de l'élasticité par régression log-log ──────────
np.random.seed(42)
n_obs = 500

# Données simulées : prix et demande avec bruit
prix_sim  = np.random.uniform(90, 200, n_obs)
# Demande log-linéaire avec ε=-1.2 (segment loisir) + bruit
elasticite_vraie = -1.2
constante = 8.0  # log(demande) constante
log_demande = constante + elasticite_vraie * np.log(prix_sim) + np.random.…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
demande_sim = np.exp(log_demande)

# Régression log-log pour estimer ε
X = np.log(prix_sim).reshape(-1,1)
y = np.log(demande_sim)
reg = LinearRegression().fit(X, y)
elasticite_est = reg.coef_[0]
r2 = reg.score(X, y)

print(f'Élasticité estimée : {elasticite_est:.3f} (vraie : {elasticite_vra… print(f'R²                 : {r2:.3f}')  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── Optimisation du prix pour maximiser le revenu ────────────── COUT_VARIABLE = 35  # €/chambre vendue CHAMBRES = 80
 def demande_pred(prix):
    """Demande prédite par le modèle log-log"""
    log_d = reg.intercept_ + elasticite_est * np.log(prix)
    return min(CHAMBRES, max(0, np.exp(log_d)))
 def contribution_negative(prix):
    """Contribution (revenu - coût variable) à minimiser (scipy minimize)"…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    d = demande_pred(prix)
    return -(prix - COUT_VARIABLE) * d
 # Optimisation res = minimize_scalar(contribution_negative, bounds=(60, 300), method='bou… prix_opt = res.x demande_opt = demande_pred(prix_opt) contribution_opt = -res.fun  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 print('\ ─── Optimisation tarifaire ─────────────────────────────') print(f'Prix optimal        : {prix_opt:.2f} €') print(f'Demande à P*        : {demande_opt:.1f} chambres') print(f'TO à P*             : {demande_opt/CHAMBRES:.1%}') print(f'Contribution totale : {contribution_opt:,.0f} €') print(f'RevPAR à P*         : {prix_opt*demande_opt/CHAMBRES:.2f} €')
 # ─── Courbe RevPAR vs Prix ──────────────────────────────────── prix_range = np.linspace(70, 250, 200) revpar_range = [prix * demande_pred(prix) / CHAMBRES for prix in prix_rang… contrib_range = [(p - COUT_VARIABLE)*demande_pred(p) for p in prix_range]  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 print('\ ─── Table de sensibilité prix / RevPAR ─────────────────') print(f'{'Prix':>6} | {'Demande':>8} | {'TO':>6} | {'RevPAR':>8} | {'Contr… print('─'*50) for prix in [90, 110, 130, prix_opt, 160, 180, 210]:  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    d = demande_pred(prix)
    to = d/CHAMBRES
    revpar = prix*d/CHAMBRES
    contrib = (prix-COUT_VARIABLE)*d
    flag = ' ← OPTIMAL' if abs(prix-prix_opt)<5 else ''
    print(f'{prix:>5.0f}€ | {d:>7.1f}ch | {to:>5.1%} | {revpar:>7.2f}€ | {…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
