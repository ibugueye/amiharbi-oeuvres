# ─────────────────────────────────────────────────────────────────
# Code 15 / Secteur 2 — Python 3
# [▶  Exemple]  Algorithme EMSR-b complet
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  4 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
from scipy.stats import norm
import pandas as pd

# ─── Définition des segments tarifaires ─────────────────────────
# Structure tarifaire d'un hôtel 4 étoiles parisien (80 chambres)
segments = pd.DataFrame({
    'segment'    : ['Super Flex', 'Flex Standard', 'Semi-flex', 'BAR', 'Pr…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'tarif'      : [220, 180, 150, 130, 105, 85],      # ADR par segment
    'demande_mu' : [10,  18,  22,  28,  20,  15],      # demande espérée p…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'demande_sig': [3,   5,   6,   8,   7,   6],       # écart-type demande
    'horizon_resa': [60,  30,  15,  7,   3,   1],      # jours avant arriv…}) segments = segments.sort_values('tarif', ascending=False).reset_index(drop…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 CHAMBRES = 80
 # ─── Algorithme EMSR-b ────────────────────────────────────────── def emsr_b(segments, capacite):
    """
    Calcule les seuils de protection pour chaque segment.
    Retourne le booking limit pour chaque classe tarifaire.
    """
    n = len(segments)
    protection = np.zeros(n)
    booking_limit = np.zeros(n)

    # Agréger les segments supérieurs
    for k in range(1, n):
        # Tarif de référence = revenu marginal du segment k (le plus bas j…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        r_low = segments.loc[k, 'tarif']

        # Agréger les segments 0..k-1 (tarifs plus élevés)
        mu_agg  = segments.loc[:k-1, 'demande_mu'].sum()
        sig_agg = np.sqrt((segments.loc[:k-1, 'demande_sig']**2).sum())
