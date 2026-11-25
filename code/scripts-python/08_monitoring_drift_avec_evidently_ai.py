# ─────────────────────────────────────────────────────────────────
# Code 8 / Secteur 8 — Python 3
# [▶  Exemple]  Monitoring drift avec Evidently AI
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  5 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install evidently
import pandas as pd
import numpy as np
from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, ClassificationPreset
from evidently.metrics import *
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 3000

features = ['age','revenus','anciennete','nb_credits',
             'taux_endet','incidents','propriete','duree_rel']

# ─── Reference (donnees d'entrainement) ──────────────────────
df_ref = pd.DataFrame({
    'age'       : np.random.randint(25, 65, N),
    'revenus'   : np.random.lognormal(10.4, 0.5, N),
    'anciennete': np.random.exponential(6, N).clip(0, 40),
    'nb_credits': np.random.poisson(2, N),
    'taux_endet': np.random.beta(2.5, 6, N),
    'incidents' : np.random.poisson(0.2, N),
    'propriete' : np.random.binomial(1, 0.4, N),
    'duree_rel' : np.random.exponential(5, N).clip(0, 35),})
df_ref['target'] = (np.random.random(N) < 0.08).astype(int)

# ─── Production J+180 : drift simule (crise + hausse taux) ───
df_prod = pd.DataFrame({
    'age'       : np.random.randint(20, 55, N),         # clients plus jeu…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'revenus'   : np.random.lognormal(10.2, 0.7, N),   # revenus plus faib…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'anciennete': np.random.exponential(4, N).clip(0, 40), # moins stables
    'nb_credits': np.random.poisson(3, N),              # plus endettes
    'taux_endet': np.random.beta(4, 5, N),              # DRIFT FORT : hau…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'incidents' : np.random.poisson(0.5, N),            # DRIFT : plus d'i…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'propriete' : np.random.binomial(1, 0.3, N),        # moins proprietai…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'duree_rel' : np.random.exponential(3, N).clip(0, 35),})
# Concept drift : meme profil -> plus de defauts (crise economique)
df_prod['target'] = (np.random.random(N) < 0.15).astype(int)  # 8% -> 15%

# ─── Rapport Evidently ───────────────────────────────────────
report = Report(metrics=[
    DataDriftPreset(drift_share=0.3),  # alerte si >30% features driftees
    ColumnDriftMetric(column_name='taux_endet'),
    ColumnDriftMetric(column_name='incidents'),
    DatasetMissingValuesMetric(),
    DatasetSummaryMetric(),
