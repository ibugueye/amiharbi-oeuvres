# ─────────────────────────────────────────────────────────────────
# Code 22 / Secteur 1 — Python 3
# [▶  Exemple]  Dashboard SaaS + modèle de churn prédictif
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)

# ─── Simulation cohortes SaaS B2B ──────────────────────────────
N_CLIENTS = 2000
dates_souscription = pd.date_range('2022-01-01', periods=N_CLIENTS, freq='…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 df = pd.DataFrame({
    'client_id'         : range(N_CLIENTS),
    'date_souscription' : dates_souscription,
    'segment'           : np.random.choice(['SMB','MM','Enterprise'], N_CL…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
