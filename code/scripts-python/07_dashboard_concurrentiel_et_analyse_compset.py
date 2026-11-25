# ─────────────────────────────────────────────────────────────────
# Code 20 / Secteur 7 — Python 3
# [▶  Exemple]  Dashboard concurrentiel et analyse compset
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np

# ─── Données simulées : notre hôtel + 5 concurrents ─────────────
np.random.seed(99)
mois = ['Jan','Fév','Mar','Avr','Mai','Jun','Jul','Aoû','Sep','Oct','Nov',…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 notre_hotel = {
    'to'    : [0.62,0.65,0.72,0.74,0.78,0.84,0.91,0.93,0.80,0.73,0.67,0.70…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'adr'   : [118,120,128,132,138,145,160,165,142,135,122,125],}
 # Génération du compset (5 hôtels) compset_data = [] for i in range(5):
    to_comp  = [x + np.random.normal(0, 0.04) for x in notre_hotel['to']]
    adr_comp = [x + np.random.normal(0, 10) for x in notre_hotel['adr']]
    compset_data.append({'to': to_comp, 'adr': adr_comp})
 # Calcul des moyennes compset to_compset  = np.mean([c['to'] for c in compset_data], axis=0) adr_compset = np.mean([c['adr'] for c in compset_data], axis=0)
 # ─── Calcul des indicateurs ─────────────────────────────────────
