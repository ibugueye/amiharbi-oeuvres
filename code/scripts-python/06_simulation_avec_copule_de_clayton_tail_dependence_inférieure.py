# ─────────────────────────────────────────────────────────────────
# Code 38 / Secteur 6 — Python 3
# [▶  Exemple]  Simulation avec copule de Clayton (tail dependence inférieure)
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
from scipy.stats import norm, t as tdist

np.random.seed(42)
N = 100_000

# ─── Copule gaussienne (corrélation simple) ────────────────────
rho = 0.6  # corrélation entre 2 actifs
