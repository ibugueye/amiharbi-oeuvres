# ─────────────────────────────────────────────────────────────────
# Code 49 / Secteur 4 — Python 3
# [▶  Exemple]  Pandas avancé : données de marché multi-actifs
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  3 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from scipy import stats

np.random.seed(42)

# ─── Création d'un dataset multi-actifs multi-dates ─────────────
tickers  = ['LVMH','TotalEnergies','Stellantis','AXA','BNP']
dates    = pd.date_range('2022-01-01','2024-12-31',freq='B')  #
jours ouvr…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

# Simulation de prix avec MBG
prix_init = {'LVMH':650,'TotalEnergies':45,'Stellantis':16,'AXA':25,'BNP':… drifts    = {'LVMH':.08,'TotalEnergies':.12,'Stellantis':.06,'AXA':.09,'BN… vols      = {'LVMH':.22,'TotalEnergies':.28,'Stellantis':.35,'AXA':.25,'BN…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 def mbg_path(S0, mu, sigma, n):
    dt = 1/252
    rendements = np.random.normal((mu-0.5*sigma**2)*dt, sigma*np.sqrt(dt),…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    return S0 * np.exp(np.cumsum(rendements))
 # Créer MultiIndex (date, ticker) records = [] for t in tickers:
    prix = mbg_path(prix_init[t], drifts[t], vols[t], len(dates))
    volume = np.random.lognormal(13, 0.5, len(dates)).astype(int)
    for i,(d,p,v) in enumerate(zip(dates,prix,volume)):
 records.append({'date':d,'ticker':t,'prix':round(p,2),'volume':v})
