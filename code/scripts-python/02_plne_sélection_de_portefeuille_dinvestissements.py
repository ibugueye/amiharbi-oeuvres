# ─────────────────────────────────────────────────────────────────
# Code 40 / Secteur 2 — Python 3
# [▶  Exemple]  PLNE : sélection de portefeuille d'investissements
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

from pulp import *
import pandas as pd
import numpy as np

# 15 projets d'investissement candidats
np.random.seed(42)
n_projets = 15
projets = [f'Proj_{i+1:02d}' for i in range(n_projets)]
