# ─────────────────────────────────────────────────────────────────
# Code 29 / Secteur 1 — Python 3
# [▶  Exemple]  Modele de frequence-severite (GLM + XGBoost)
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.linear_model import PoissonRegressor, GammaRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error
from sklearn.preprocessing import LabelEncoder
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 50_000

# ─── Portfolio auto assurance ──────────────────────────────────
df = pd.DataFrame({
    'age_conducteur'  : np.random.randint(18, 80, N),
    'age_vehicule'    : np.random.randint(0, 20, N),
