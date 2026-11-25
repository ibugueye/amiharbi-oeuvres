# ─────────────────────────────────────────────────────────────────
# Code 44 / Secteur 6 — Python 3
# [▶  Exemple]  Random Forest : scoring de défaut et importance des variables © 2025 Amiharbi Eyeug  ·  github.com/ibugueye/cdg-datascience94 CdG & Data Science — Référentiel CompletCodes · Théories · Explications
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, StratifiedKFold, cro…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
from sklearn.metrics import (classification_report, roc_auc_score,
                              precision_recall_curve, roc_curve)
from sklearn.calibration import CalibratedClassifierCV
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
n = 5000

# ─── Dataset de scoring crédit simulé ─────────────────────────
df = pd.DataFrame({
    'age'              : np.random.randint(18,75,n),
    'revenus_annuels'  : np.random.lognormal(10.5,0.5,n).round(),
    'anciennete_emploi': np.random.exponential(5,n).clip(0,40),
    'nb_credits_actifs': np.random.poisson(2,n),
    'taux_endettement' : np.random.beta(2,5,n),
    'nb_incidents_12m' : np.random.poisson(0.3,n),
    'duree_relation'   : np.random.exponential(4,n).clip(0,30),
