# ─────────────────────────────────────────────────────────────────
# Code 11 / Secteur 2 — Python 3
# [▶  Exemple]  Forecast hiérarchique avec réconciliation top-down
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
from prophet import Prophet
from sklearn.metrics import mean_absolute_percentage_error
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)

# ─── Simulation : 3 catégories, 9 SKUs, 2 ans de ventes ────────
dates = pd.date_range('2022-01-01', '2024-01-01', freq='W')
n = len(dates)
t = np.arange(n)

# Profils saisonniers par catégorie
categories = {
    'Boissons'  : {'base':5000, 'amp':1500, 'phase':0, 'trend':10},
    'Snacking'  : {'base':3000, 'amp':800,  'phase':1.5, 'trend':5},
    'Epicerie'  : {'base':8000, 'amp':600,  'phase':0.5, 'trend':8},}
skus_par_cat = 3

records = []
for cat, params in categories.items():
