# ─────────────────────────────────────────────────────────────────
# Code 5 / Secteur 5 — Python 3
# [★  EXERCICE CORRIGÉ]  Scorecard WoE complete
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 5000

df = pd.DataFrame({
    'age'             : np.random.randint(18, 75, N),
    'taux_endet'      : np.random.beta(2.5, 6, N),
    'nb_incidents'    : np.random.poisson(0.3, N),
    'anciennete_emp'  : np.random.exponential(6, N).clip(0, 40),
    'revenus'         : np.random.lognormal(10.3, 0.5, N),})
logit = (-2 + 0.3*df['taux_endet']*5 + 0.7*df['nb_incidents']
         - 0.015*df['age'] + np.random.randn(N)*0.5)
df['defaut'] = (1/(1+np.exp(-logit)) > np.random.random(N)).astype(int)

def calculer_woe_iv(serie, target, n_bins=5):
    df_woe = pd.DataFrame({'x': serie, 'y': target})
    df_woe['bin'] = pd.qcut(serie, q=n_bins, duplicates='drop')
    total_bons = (target==0).sum()
    total_mauvais = (target==1).sum()
    stats = df_woe.groupby('bin')['y'].agg(
        n_total='count',
        n_mauvais='sum'
    )
    stats['n_bons'] = stats['n_total'] - stats['n_mauvais']
    stats['dist_bons']    = stats['n_bons']    / max(total_bons, 1)
    stats['dist_mauvais'] = stats['n_mauvais'] / max(total_mauvais, 1)
    eps = 1e-6
    stats['woe'] = np.log((stats['dist_bons'] + eps) / (stats['dist_mauvai…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
