# ─────────────────────────────────────────────────────────────────
# Code 14 / Secteur 1 — Python 3
# [▶  Exemple]  Analyse RevPAR et décomposition performance
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# ─── Données hôtel 4 étoiles : 80 chambres ──────────────────────
np.random.seed(42)

# Générer 365 jours de données
dates = pd.date_range('2024-01-01', periods=365, freq='D')
n = len(dates)

# Saisonnalité réaliste (sinus + tendance + bruit)
t = np.arange(n)
saison = 15 * np.sin(2*np.pi*t/365 - np.pi/2)  # creux hiver, pic
été
we_effect = np.where(pd.DatetimeIndex(dates).dayofweek >= 4, 12, 0)
# bon…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

# ADR simulé (€)
ADR_base = 135
adr = ADR_base + saison + we_effect + np.random.normal(0, 8, n)
adr = np.clip(adr, 80, 220)

# Taux d'occupation simulé
TO_base = 0.74
to_raw = TO_base + saison/100 + we_effect/100 + np.random.normal(0, 0.05, … to = np.clip(to_raw, 0.30, 0.99)  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 CHAMBRES = 80
 df = pd.DataFrame({
    'date'        : dates,
    'jour_semaine': pd.DatetimeIndex(dates).day_name(),
    'mois'        : pd.DatetimeIndex(dates).month,
    'adr'         : adr.round(2),
    'taux_occ'    : to.round(4),
    'nuits_vendues': (to * CHAMBRES).round(0).astype(int),})
