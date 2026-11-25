# ─────────────────────────────────────────────────────────────────
# Code 52 / Secteur 7 — Python 3
# [▶  Exemple]  Comparaison Ridge / Lasso / ElasticNet avec cross-validation
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, Lasso, ElasticNet, RidgeCV
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score, KFold
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, r2_score

np.random.seed(42)
n, p = 800, 30  # 800 observations, 30 features

# ─── Dataset : prévision marge opérationnelle ──────────────────
X_raw = np.random.randn(n, p)
# Seulement 8 features vraiment pertinentes + bruit
vrais_beta = np.zeros(p)
vrais_beta[:8] = np.random.randn(8) * 2
y = X_raw @ vrais_beta + np.random.randn(n) * 3

feature_names = [f'F{i:02d}' for i in range(p)]
X = pd.DataFrame(X_raw, columns=feature_names)

# ─── Pipelines avec normalisation ─────────────────────────────
cv = KFold(n_splits=5, shuffle=True, random_state=42)

modeles = {
