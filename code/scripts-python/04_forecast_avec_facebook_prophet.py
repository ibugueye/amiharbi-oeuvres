# ─────────────────────────────────────────────────────────────────
# Code 17 / Secteur 4 — Python 3
# [▶  Exemple]  Forecast avec Facebook Prophet
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

# pip install prophet
from prophet import Prophet
from prophet.diagnostics import cross_validation, performance_metrics
import pandas as pd
import numpy as np

# ─── Génération de données hôtelières réalistes ─────────────────
np.random.seed(42)
dates = pd.date_range('2022-01-01', '2024-12-31', freq='D')
n = len(dates)
t = np.arange(n)

# Composantes du RevPAR
tendance   = 80 + 0.015*t                           # tendance
haussière
saison_an  = 18*np.sin(2*np.pi*t/365 - np.pi/2)    # saisonnalité
annuelle
saison_sem = 12*(pd.DatetimeIndex(dates).dayofweek>=4).astype(float)
# WE
jours_feries = np.zeros(n)
# Jours fériés français impactant (Noël, Pâques, été)
for i,d in enumerate(dates):
