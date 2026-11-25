# ─────────────────────────────────────────────────────────────────
# Code 3 / Secteur 3 — Python 3
# [▶  Exemple]  Pipeline scorecard complet avec WoE et Information Value
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, KohonenGini
from sklearn.model_selection import StratifiedKFold
import warnings; warnings.filterwarnings('ignore')

# ─── Génération dataset crédit (10 000 demandes) ────────────────
np.random.seed(42)
N = 10_000
df = pd.DataFrame({
    'age'          : np.random.randint(18, 75, N),
    'revenu'       : np.random.lognormal(10.4, 0.6, N),
    'anciennete'   : np.random.exponential(6, N).clip(0, 40),
    'nb_credits'   : np.random.poisson(2.2, N),
    'taux_endet'   : np.random.beta(2.5, 6, N),
    'incidents'    : np.random.poisson(0.25, N),
    'duree_rel'    : np.random.exponential(5, N).clip(0, 35),
    'immo'         : np.random.binomial(1, 0.40, N),})
log_odds = (-2.8 + 0.3*df['taux_endet']*5 + 0.6*df['incidents']
            - 0.1*df['anciennete'] - 0.4*df['immo'] + np.random.randn(N)*0… df['bad'] = (1/(1+np.exp(-log_odds)) > np.random.random(N)).astype(int) print(f'Taux de defaut : {df.bad.mean():.1%}')  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── Calcul WoE et Information Value ──────────────────────────── def compute_woe_iv(df, feature, target, n_bins=5):
    df2 = df[[feature, target]].copy()
    df2['bin'] = pd.qcut(df2[feature], q=n_bins, duplicates='drop')
    total_bad  = df2[target].sum()
    total_good = len(df2) - total_bad
