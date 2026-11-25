# ─────────────────────────────────────────────────────────────────
# Code 12 / Secteur 3 — Python 3
# [★  EXERCICE CORRIGÉ]  Comparaison MAPE vs RMSSE vs wMAPE
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd

np.random.seed(42)

# 3 SKUs avec profils tres differents
n_semaines = 52

# SKU_001 : produit a forte demande (eau minerale, 1500 u/sem)
y_001 = np.maximum(0, np.random.normal(1500, 150, n_semaines).astype(int))
f_001 = y_001 + np.random.normal(0, 200, n_semaines)

# SKU_042 : sel cuisine, demande intermittente (0-5 u/sem)
y_042 = np.random.poisson(0.8, n_semaines)  # beaucoup de zeros
f_042 = np.maximum(0, np.random.normal(0.8, 1.5, n_semaines))

# SKU_118 : produit saisonnier (glaces, 0 en hiver, 800 en ete)
