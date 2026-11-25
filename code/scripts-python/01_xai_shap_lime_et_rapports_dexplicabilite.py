# ─────────────────────────────────────────────────────────────────
# Code 61 / Secteur 1 — Python 3
# [▶  Exemple]  XAI : SHAP, LIME et rapports d'explicabilite
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
import shap
import lime
import lime.lime_tabular
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import train_test_split
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 5000

# Dataset credit
df = pd.DataFrame({
    'age'          : np.random.randint(20, 70, N),
    'revenus'      : np.random.lognormal(10.4, 0.6, N),
    'anciennete'   : np.random.exponential(6, N).clip(0, 40),
    'nb_credits'   : np.random.poisson(2, N),
    'taux_endet'   : np.random.beta(2.5, 6, N),
    'incidents'    : np.random.poisson(0.25, N),
    'propriete'    : np.random.binomial(1, 0.4, N),})
df['defaut'] = (1/(1+np.exp(-(-2.5 + 0.3*df['taux_endet']*5
    + 0.6*df['incidents'] - 0.3*df['propriete']
    + np.random.randn(N)*0.4))) > np.random.random(N)).astype(int)

features = [c for c in df.columns if c != 'defaut']
X, y = df[features], df['defaut']
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y,…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 model = GradientBoostingClassifier(n_estimators=200, max_depth=4, random_s… model.fit(X_tr, y_tr)  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── SHAP : valeurs de Shapley ──────────────────────────────── explainer   = shap.TreeExplainer(model) shap_values = explainer.shap_values(X_te)
 # Importance globale mean_shap = pd.Series(np.abs(shap_values).mean(axis=0), index=features) print('=== IMPORTANCE SHAP GLOBALE (impact moyen) ===') print(mean_shap.sort_values(ascending=False).round(4))
 # Explication individuelle — RGPD Art.22 client_idx = 42
