# ─────────────────────────────────────────────────────────────────
# Code 42 / Secteur 4 — Python 3
# [▶  Exemple]  Monte Carlo : VaR, CVaR et stress testing
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from scipy.stats import norm, t as tdist

np.random.seed(42)
N_SIM    = 200_000
HORIZON  = 252   # 1 an en jours de trading
DT       = 1/252

# ─── Paramètres portefeuille ───────────────────────────────────
S0       = 1_000_000  # valeur initiale (1M€)
mu_ann   = 0.08       # rendement annuel espéré
sig_ann  = 0.20       # volatilité annuelle
rf       = 0.035      # taux sans risque

# ─── Simulation GBM ───────────────────────────────────────────
Z = np.random.standard_normal((N_SIM, HORIZON))
log_ret = (mu_ann - 0.5*sig_ann**2)*DT + sig_ann*np.sqrt(DT)*Z
prix = S0 * np.exp(np.cumsum(log_ret, axis=1))
PnL_final = prix[:, -1] - S0  # P&L sur l'horizon 1 an

# ─── VaR et CVaR ──────────────────────────────────────────────
niveaux = [0.99, 0.975, 0.95, 0.90]
print('=== MESURES DE RISQUE — PORTEFEUILLE 1M€ ===')
print(f'{"Niveau":<10} {"VaR (€)":>14} {"CVaR/ES (€)":>16} {"Prob. perte":… print('-'*58) for alpha in niveaux:  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    var  = -np.percentile(PnL_final, (1-alpha)*100)
