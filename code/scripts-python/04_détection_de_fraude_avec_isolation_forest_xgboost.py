# ─────────────────────────────────────────────────────────────────
# Code 4 / Secteur 4 — Python 3
# [▶  Exemple]  Détection de fraude avec Isolation Forest + XGBoost
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  4 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import xgboost as xgb
from sklearn.metrics import (classification_report, average_precision_scor…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                              precision_recall_curve)
from sklearn.model_selection import train_test_split
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N_LEGIT, N_FRAUD = 100_000, 300  # 0.3% de fraude

# ─── Génération transactions ────────────────────────────────────
# Transactions légitimes
legit = pd.DataFrame({
    'montant'     : np.random.lognormal(4, 1.5, N_LEGIT),
    'heure'       : np.random.choice(range(24), N_LEGIT,
                     p=[0.02]*6+[0.06]*6+[0.09]*6+[0.05]*6),
    'dist_km'     : np.random.exponential(15, N_LEGIT),
    'nb_txn_24h'  : np.random.poisson(3, N_LEGIT),
    'pays_etranger': np.random.binomial(1, 0.05, N_LEGIT),
    'categorie'   : np.random.choice([0,1,2,3,4], N_LEGIT),
    'is_fraud'    : 0})

# Transactions frauduleuses (comportement différent)
fraud = pd.DataFrame({
    'montant'     : np.random.lognormal(6, 0.8, N_FRAUD),  # montants élev…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'heure'       : np.random.choice([2,3,4,23,0,1], N_FRAUD),  # nuit
    'dist_km'     : np.random.exponential(500, N_FRAUD),   # loin domicile
    'nb_txn_24h'  : np.random.poisson(12, N_FRAUD),        # rafale de txn
    'pays_etranger': np.random.binomial(1, 0.65, N_FRAUD), # pays étranger
    'categorie'   : np.random.choice([0,1,2,3,4], N_FRAUD),
    'is_fraud'    : 1})

df = pd.concat([legit, fraud], ignore_index=True).sample(frac=1, random_st… features = ['montant','heure','dist_km','nb_txn_24h','pays_etranger','cate… X, y = df[features], df['is_fraud'] X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2,  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                                            stratify=y, random_state=42)
 # ─── Étape 1 : Détection anomalies non supervisée (Isolation Forest) iso = IsolationForest(n_estimators=200, contamination=0.003, random_state=…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
