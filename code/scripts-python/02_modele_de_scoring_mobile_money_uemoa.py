# ─────────────────────────────────────────────────────────────────
# Code 25 / Secteur 2 — Python 3
# [▶  Exemple]  Modele de scoring mobile money (UEMOA)
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.model_selection import train_test_split, StratifiedKFold
from sklearn.preprocessing import StandardScaler
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 8000  # clients avec historique mobile money

# ─── Simulation donnees mobile money (Wave/Orange Money style) ─
df = pd.DataFrame({
    # Volumes et frequences
    'nb_transactions_30j'   : np.random.poisson(12, N),
    'montant_total_recu_30j': np.random.lognormal(10, 1.2, N),  # FCFA
    'montant_total_envoye_30j': np.random.lognormal(9.8, 1.1, N),
    'montant_epargne_30j'   : np.random.lognormal(8.5, 1.5, N).clip(0),

    # Patterns comportementaux
    'nb_jours_actifs_90j'   : np.random.randint(5, 90, N),
    'nb_destinataires_uniq' : np.random.poisson(5, N)+1,  # reseau social
    'pct_transactions_regulieres': np.random.beta(6, 4, N),  # regularite
    'anciennete_compte_mois': np.random.randint(1, 60, N),

    # Patterns de revenus
    'regularite_revenus'    : np.random.beta(5, 3, N),   # 1=tres regulier
    'pic_salarial_detecte'  : np.random.binomial(1, 0.4, N),  # virement m…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'saisonnalite_score'    : np.random.beta(4, 4, N),

    # Comportement de remboursement (si micro-credit precedent)
    'a_deja_emprunte'       : np.random.binomial(1, 0.35, N),
    'taux_remb_precedent'   : np.where(np.random.binomial(1, 0.35, N),
                              np.random.beta(8, 2, N), np.nan),

    # Contexte
