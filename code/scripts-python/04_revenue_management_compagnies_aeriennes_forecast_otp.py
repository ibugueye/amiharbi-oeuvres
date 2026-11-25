# ─────────────────────────────────────────────────────────────────
# Code 32 / Secteur 4 — Python 3
# [▶  Exemple]  Revenue management compagnies aeriennes + forecast OTP
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegre…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
from sklearn.metrics import roc_auc_score, mean_absolute_percentage_error
from sklearn.model_selection import train_test_split
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)

# ─── Partie 1 : Revenue Management — Forecast demande par vol ──
N_VOLS = 5000
df_vols = pd.DataFrame({
    'route'          : np.random.choice(['CDG-JFK','CDG-DXB','ORY-BCN','LY…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'jours_avant'    : np.random.randint(1, 365, N_VOLS),
    'jour_semaine'   : np.random.randint(0, 7, N_VOLS),
    'mois'           : np.random.randint(1, 13, N_VOLS),
    'prix_affiche'   : np.random.lognormal(5.2, 0.6, N_VOLS),
    'prix_concurrent': np.random.lognormal(5.1, 0.7, N_VOLS),
    'nb_sieges_dispo': np.random.randint(20, 200, N_VOLS),
    'evenement_local': np.random.binomial(1, 0.1, N_VOLS),
