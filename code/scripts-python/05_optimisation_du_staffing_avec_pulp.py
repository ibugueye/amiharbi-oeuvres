# ─────────────────────────────────────────────────────────────────
# Code 18 / Secteur 5 — Python 3
# [▶  Exemple]  Optimisation du staffing avec PuLP
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

from pulp import *
import pandas as pd
import numpy as np

# ─── Prévisions d'occupation sur 7 jours ────────────────────────
# (issu du forecast Prophet de la section précédente)
jours = ['Lun','Mar','Mer','Jeu','Ven','Sam','Dim']
to_prevu = [0.68, 0.71, 0.74, 0.78, 0.85, 0.92, 0.76]  # forecast TO
CHAMBRES = 80
nuits_prevues = [int(to*CHAMBRES) for to in to_prevu]

# ─── Paramètres RH et coûts ──────────────────────────────────────
# Contrats disponibles : temps plein (8h), temps partiel matin (4h), soir …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
COUT_PLEIN   = 180  # € / vacation (jour)
COUT_PARTIEL = 100  # € / vacation
COUT_EXTRA   = 240  # € / vacation (coût majoré extra)

# Ratio housekeeping : 1 agent pour max 16 chambres
RATIO_HK = 16

# ─── Programme d'optimisation ────────────────────────────────────
prob = LpProblem('Staffing_Hotel', LpMinimize)

# Variables : agents temps plein, partiels, extras par jour
plein   = [LpVariable(f'plein_{j}',   lowBound=0, cat='Integer') for j in … partiel = [LpVariable(f'partiel_{j}', lowBound=0, cat='Integer') for j in … extra   = [LpVariable(f'extra_{j}',   lowBound=0, cat='Integer') for j in …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # Objectif : minimiser le coût total de la semaine prob += lpSum([
    COUT_PLEIN*plein[j] + COUT_PARTIEL*partiel[j] + COUT_EXTRA*extra[j]
    for j in range(7)
