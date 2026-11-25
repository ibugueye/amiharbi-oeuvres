# ─────────────────────────────────────────────────────────────────
# Code 51 / Secteur 6 — Python 3
# [▶  Exemple]  Régression MCO et tests de robustesse
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import statsmodels.api as sm
import statsmodels.stats.diagnostic as diag
from statsmodels.stats.stattools import durbin_watson
import pandas as pd
import numpy as np

# ─── Modèle de régression : déterminants du RevPAR hôtelier ─────
np.random.seed(42)
n = 365

# Variables explicatives
df = pd.DataFrame({
    'taux_occ'     : np.random.beta(8,3,n),           # TO observé
    'indice_confiance': np.random.normal(100,10,n),    # confiance consomm…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'prix_concurrent': np.random.normal(130,20,n),     # ADR compset
    'weekend'      : (np.arange(n)%7>=5).astype(int), # binaire WE
    'mois_ete'     : ((np.arange(n)%365)//30).apply(
        lambda m: 1 if 5<=m<=8 else 0) if False else
 np.where((np.arange(n)%365//30>=5)&(np.arange(n)%365//30<=8),1,0),})
# RevPAR = f(variables) + bruit
true_beta = [0, 0.6, 0.3, 0.4, 12, 18]  # intercept + 5 betas
df['revpar'] = (80*df['taux_occ'] + 0.3*df['indice_confiance'] +
               0.4*df['prix_concurrent'] + 12*df['weekend'] +
               18*df['mois_ete'] + np.random.normal(0,5,n))

# ─── Estimation MCO ──────────────────────────────────────────────
X =
sm.add_constant(df[['taux_occ','indice_confiance','prix_concurrent',
