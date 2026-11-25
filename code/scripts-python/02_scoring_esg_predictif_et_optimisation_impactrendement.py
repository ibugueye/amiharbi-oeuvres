# ─────────────────────────────────────────────────────────────────
# Code 62 / Secteur 2 — Python 3
# [▶  Exemple]  Scoring ESG predictif et optimisation impact-rendement
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from scipy.optimize import minimize

np.random.seed(42)
N_ENT = 200

# Dataset entreprises avec scores ESG et performance financiere
df = pd.DataFrame({
    'emissions_co2'    : np.random.lognormal(4, 1, N_ENT),    # tCO2eq/M€ …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'pct_femmes_dir'   : np.random.beta(4, 6, N_ENT),         # % femmes d…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'score_gouvernance': np.random.beta(6, 4, N_ENT) * 100,   # 0-100
    'investissement_rd': np.random.lognormal(2, 1, N_ENT),    # % CA
    'formation_h_emp'  : np.random.lognormal(3, 0.8, N_ENT),  # heures/an
    'dette_nette_ebitda': np.random.normal(2.5, 1.5, N_ENT),  # levier
