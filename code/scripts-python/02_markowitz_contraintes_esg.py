# ─────────────────────────────────────────────────────────────────
# Code 34 / Secteur 2 — Python 3
# [★  EXERCICE CORRIGÉ]  Markowitz + contraintes ESG
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
from scipy.optimize import minimize
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)

actifs = ['TotalEnergies','BNP','L-Oreal','Danone','Airbus']
