# ─────────────────────────────────────────────────────────────────
# Code 23 / Secteur 2 — Python 3
# [▶  Exemple]  Modèle de cash et runway avec Monte Carlo
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd

np.random.seed(42)
N_SIM = 50_000

# ─── Paramètres de la startup (SaaS B2B, Série A) ─────────────
CASH_INIT   = 5_000_000  # 5M€ levés
ARR_INIT    = 800_000    # ARR actuel
BURN_FIXE   = 280_000    # charges fixes mensuelles
N_MOIS      = 24         # horizon simulation

# Distributions des variables incertaines
GROWTH_MU, GROWTH_SIG = 0.08, 0.03   # croissance ARR mensuelle
CHURN_MU,  CHURN_SIG  = 0.015, 0.006 # churn mensuel
BURN_VAR_MU = 0.3  # coûts variables = 30% des revenus

runways_positifs = []
arr_finals       = []
cash_profiles    = []

for sim in range(N_SIM):
    cash = CASH_INIT
    mrr  = ARR_INIT / 12
    runway = N_MOIS  # par défaut : survit sur 24 mois
    cash_sim = [cash]

    for m in range(1, N_MOIS+1):
        growth = np.random.normal(GROWTH_MU, GROWTH_SIG)
        churn  = max(0, np.random.normal(CHURN_MU, CHURN_SIG))
        mrr    = mrr * (1 + growth - churn)
        revenus_m = mrr
        charges_m = BURN_FIXE + revenus_m * BURN_VAR_MU
        cash += revenus_m - charges_m
        cash_sim.append(cash)
        if cash <= 0:
            runway = m
            break

    runways_positifs.append(runway)
    arr_finals.append(mrr * 12)
    if sim < 1000:  # stocker seulement 1000 profils
        cash_profiles.append(cash_sim)

print('=== ANALYSE MONTE CARLO — RUNWAY STARTUP ===')
proba_survie = (np.array(runways_positifs) == N_MOIS).mean() * 100
print(f'Probabilité de survivre 24 mois : {proba_survie:.1f}%')
print(f'Runway médian                   : {np.median(runways_positifs):.0f… print(f'Runway P10 (pessimiste)         : {np.percentile(runways_positifs,… print(f'ARR médian à 24 mois            : {np.median(arr_finals)/1e6:.2f} … print(f'ARR P90 (optimiste)             : {np.percentile(arr_finals,90)/1e…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
