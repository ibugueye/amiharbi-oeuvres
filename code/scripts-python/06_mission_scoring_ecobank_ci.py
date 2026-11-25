# ─────────────────────────────────────────────────────────────────
# Code 6 / Secteur 6 — Python 3
# [★  EXERCICE CORRIGÉ]  Mission scoring Ecobank CI
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
import xgboost as xgb
import shap
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 4000  # PME avec dossier complet

# ─── Source 1 : Bilans SYSCOHADA ──────────────────────────────
df_bilan = pd.DataFrame({
    'autonomie_fin'  : np.random.beta(4, 6, N),
    'liquidite_gen'  : np.random.lognormal(0.2, 0.5, N),
    'taux_ebe'       : np.random.normal(0.08, 0.06, N),
    'rotation_stocks': np.random.lognormal(1.5, 0.8, N),
    'dso_jours'      : np.random.gamma(5, 8, N),
    'levier'         : np.random.lognormal(0.5, 0.7, N),})

# ─── Source 2 : Donnees Mobile Money ──────────────────────────
df_mm = pd.DataFrame({
    'vol_recu_moy_30j'  : np.random.lognormal(9, 1, N),
    'regularite_revenus': np.random.beta(5, 3, N),
    'nb_txn_30j'        : np.random.poisson(15, N),
    'epargne_ratio'     : np.random.beta(2, 8, N),
    'anciennete_mm_mois': np.random.randint(3, 60, N),})

# ─── Source 3 : Historique remboursement interne ──────────────
df_hist = pd.DataFrame({
    'nb_credits_anterieurs': np.random.poisson(1.5, N),
    'taux_remb_historique' : np.random.beta(8, 2, N),
    'max_jours_retard'     : np.random.exponential(10, N).clip(0, 180),
    'incidents_12m'        : np.random.poisson(0.3, N),})

# Fusionner les 3 sources
df = pd.concat([df_bilan, df_mm, df_hist], axis=1)

# Variable cible
log_odds = (-2
    + 0.8 * df['levier']
    - 0.5 * df['autonomie_fin']
    + 0.6 * df['incidents_12m']
    - 0.8 * df['taux_remb_historique']
    - 0.5 * df['regularite_revenus']
    + np.random.randn(N)*0.4)
df['defaut'] = (1/(1+np.exp(-log_odds)) > np.random.random(N)).astype(int)
print(f'Taux defaut : {df["defaut"].mean():.1%}')

# ─── Audit qualite donnees ─────────────────────────────────────
print('\ === AUDIT QUALITE DONNEES ===')
missing = df.isnull().sum()
print(f'Variables avec NA : {(missing>0).sum()}')
print(f'Lignes completes  : {df.notna().all(axis=1).sum()}/{N}')

# ─── Modele actuel (baseline) : LR sur 4 vars financieres ─────
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
features_base = ['autonomie_fin','liquidite_gen','taux_ebe','levier']
features_full = df.columns.drop('defaut').tolist()

X_base = df[features_base]
X_full = df[features_full]
y      = df['defaut']

# Backtesting temporel strict (TimeSeriesSplit)
tscv = TimeSeriesSplit(n_splits=5)

aucs_base, aucs_xgb = [], []
for fold, (tr_idx, te_idx) in enumerate(tscv.split(X_full)):
    # Modele baseline
    sc = StandardScaler()
    lr = LogisticRegression(random_state=42, max_iter=500)
