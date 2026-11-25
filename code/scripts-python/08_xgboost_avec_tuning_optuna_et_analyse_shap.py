# ─────────────────────────────────────────────────────────────────
# Code 53 / Secteur 8 — Python 3
# [▶  Exemple]  XGBoost avec tuning Optuna et analyse SHAP
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  5 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install xgboost optuna shap
import xgboost as xgb
import optuna
import shap
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score
import warnings; warnings.filterwarnings('ignore')
optuna.logging.set_verbosity(optuna.logging.WARNING)

# Réutiliser le dataset de scoring crédit du chapitre 9
np.random.seed(42)
n = 5000
df = pd.DataFrame({
    'age'              : np.random.randint(18,75,n),
    'revenus_annuels'  : np.random.lognormal(10.5,0.5,n),
    'anciennete_emploi': np.random.exponential(5,n).clip(0,40),
    'nb_credits_actifs': np.random.poisson(2,n),
    'taux_endettement' : np.random.beta(2,5,n),
    'nb_incidents_12m' : np.random.poisson(0.3,n),
    'duree_relation'   : np.random.exponential(4,n).clip(0,30),
    'propriete_immo'   : np.random.binomial(1,0.45,n),
    'montant_demande'  : np.random.lognormal(9,1,n),})
log_odds = -3 + 0.2*df['taux_endettement'] + 0.5*df['nb_incidents_12m'] + …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
df['defaut'] = (1/(1+np.exp(-log_odds)) > np.random.random(n)).astype(int)

X, y = df.drop('defaut',axis=1), df['defaut']
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

# ─── Optimisation Bayésienne des hyperparamètres (Optuna) ───────
def objective(trial):
    params = {
        'n_estimators'      : trial.suggest_int('n_estimators', 100, 500),
        'max_depth'         : trial.suggest_int('max_depth', 3, 8),
        'learning_rate'     : trial.suggest_float('learning_rate', 0.01, 0…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'subsample'         : trial.suggest_float('subsample', 0.6, 1.0),
        'colsample_bytree'  : trial.suggest_float('colsample_bytree', 0.6,…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'reg_alpha'         : trial.suggest_float('reg_alpha', 1e-4, 10, l…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'reg_lambda'        : trial.suggest_float('reg_lambda', 1e-4, 10, …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'scale_pos_weight'  : (y==0).sum()/(y==1).sum(),
        'eval_metric'       : 'auc',
        'use_label_encoder' : False,
        'random_state'      : 42,
    }
    auc_scores = []
    for train_idx, val_idx in cv.split(X,y):
        m = xgb.XGBClassifier(**params)
        m.fit(X.iloc[train_idx], y.iloc[train_idx],
