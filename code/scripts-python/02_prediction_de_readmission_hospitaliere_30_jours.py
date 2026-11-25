# ─────────────────────────────────────────────────────────────────
# Code 30 / Secteur 2 — Python 3
# [▶  Exemple]  Prediction de readmission hospitaliere (30 jours)
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 8_000  # sejours hospitaliers

# ─── Dataset sejours hospitaliers (anonymise) ─────────────────
df = pd.DataFrame({
    'age'              : np.random.randint(18, 95, N),
    'nb_comorbidites'  : np.random.poisson(2.5, N),
    'dms'              : np.random.exponential(5, N).clip(1, 60),
    'nb_medics'        : np.random.poisson(6, N),
    'score_charlson'   : np.random.randint(0, 12, N),  # indice comorbidite
    'nb_readmissions_1an': np.random.poisson(0.8, N),
