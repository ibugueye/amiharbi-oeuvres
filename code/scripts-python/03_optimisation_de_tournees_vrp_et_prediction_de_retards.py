# ─────────────────────────────────────────────────────────────────
# Code 31 / Secteur 3 — Python 3
# [▶  Exemple]  Optimisation de tournees (VRP) et prediction de retards
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)

# ─── Partie 1 : Prediction de retards de livraison ─────────────
N = 20_000
df_liv = pd.DataFrame({
    'heure_depart'    : np.random.randint(6, 22, N),
    'jour_semaine'    : np.random.randint(0, 7, N),
    'distance_km'     : np.random.lognormal(3.5, 0.8, N),
    'nb_arrets'       : np.random.poisson(8, N),
    'poids_charge_t'  : np.random.lognormal(1, 0.5, N),
