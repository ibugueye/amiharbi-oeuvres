# ─────────────────────────────────────────────────────────────────
# Code 36 / Secteur 4 — Python 3
# [▶  Exemple]  Calcul d'équilibres de Nash par best-response
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd
from itertools import product

# ─── Jeu de duopole : guerre des prix ─────────────────────────
# 2 entreprises (A et B) choisissent leur prix : Haut (H) ou Bas (B)
# Matrices de gains (marge en M€/an)

# Entreprise A (lignes) vs Entreprise B (colonnes)
gains_A = np.array([
    [8,  2],   # A choisit Haut : [B choisit Haut, B choisit Bas]
    [12, 5],   # A choisit Bas  : [B choisit Haut, B choisit Bas]
