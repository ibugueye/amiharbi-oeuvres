# ─────────────────────────────────────────────────────────────────
# Code 45 / Secteur 7 — Python 3
# [★  EXERCICE CORRIGÉ]  VAN Monte Carlo Brasseries du Maroc
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from scipy.stats import lognorm

np.random.seed(42)
N_SIM  = 100_000
N_ANS  = 10
WACC   = 0.098
IS     = 0.31
CAPEX  = 180e6  # MAD

# Parametres de base
PRIX_UNITE       = 420    # MAD/hl
COUT_VAR_UNITE   = 180    # MAD/hl (dont orge ~40%)
COUTS_FIXES_AN   = 28e6   # MAD/an (hors amort.)
CAPACITE_BASE    = 2e6    # hl/an (annee 1)
AMORT_LINEAIRE   = CAPEX / N_ANS

# Simulation
vans = []
for sim in range(N_SIM):
    # Variables stochastiques independantes par simulation
    croissance_marche = np.random.normal(0.06, 0.025, N_ANS).clip(-0.10, 0…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    choc_orge = lognorm.rvs(s=0.20, scale=1.0, size=N_ANS)  # multiplicate…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    risque_reglementaire = np.random.binomial(1, 0.05, N_ANS)  # 5%/an

    van = -CAPEX
    volume = CAPACITE_BASE

    for an in range(N_ANS):
