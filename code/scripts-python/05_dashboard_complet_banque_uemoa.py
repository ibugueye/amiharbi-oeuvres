# ─────────────────────────────────────────────────────────────────
# Code 28 / Secteur 5 — Python 3
# [▶  Exemple]  Dashboard complet banque UEMOA
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np

np.random.seed(42)

# ─── Portefeuille BCA — 4 pays, 6 segments ────────────────────
pays = ['Senegal','Cote d Ivoire','Mali','Burkina Faso']
segments = ['Grandes Entreprises','PME','Micro','Agriculture','Particulier…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # Encours par pays et segment (milliards FCFA) encours_data = np.array([
    [120, 80, 30, 25, 60, 15],   # Senegal
    [150, 95, 20, 40, 70, 10],   # Cote d'Ivoire
    [ 40, 50, 25, 60, 30,  5],   # Mali
    [ 30, 40, 20, 45, 25,  5],   # Burkina Faso
