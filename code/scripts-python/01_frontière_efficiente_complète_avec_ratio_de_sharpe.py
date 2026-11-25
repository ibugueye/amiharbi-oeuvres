# ─────────────────────────────────────────────────────────────────
# Code 33 / Secteur 1 — Python 3
# [▶  Exemple]  Frontière efficiente complète avec ratio de Sharpe
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from scipy.optimize import minimize
import warnings; warnings.filterwarnings('ignore')

# 6 actifs CAC40 — paramètres calibrés sur données historiques 2019-2024
actifs = ['TotalEnergies', 'LVMH', 'BNP Paribas', "L'Oréal", 'Airbus', 'Da…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
