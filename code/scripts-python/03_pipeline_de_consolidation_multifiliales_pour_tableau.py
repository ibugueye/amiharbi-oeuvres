# ─────────────────────────────────────────────────────────────────
# Code 58 / Secteur 3 — Python 3
# [▶  Exemple]  Pipeline de consolidation multi-filiales pour Tableau
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from pathlib import Path

np.random.seed(42)

# ─── Simulation données 5 filiales hétérogènes ─────────────────
filiales = {
    'France'  : {'devise':'EUR','taux':1.00,'plan':'PCG'}
    'Maroc'   : {'devise':'MAD','taux':0.092,'plan':'PCG_MA'}
    'Senegal' : {'devise':'XOF','taux':0.00152,'plan':'SYSCOHADA'}
    'Canada'  : {'devise':'CAD','taux':0.69,'plan':'IFRS'}
    'Belgique': {'devise':'EUR','taux':1.00,'plan':'PCG'}}

# Mapping plan de comptes vers plan de comptes groupe
mapping_comptes = {
    '70'     : 'CA_Produits',   '707': 'CA_Produits'
    '600'    : 'Achats',         '601': 'Achats'
    '641'    : 'Masse_Salariale','645': 'Charges_Sociales'
    '68'     : 'Amortissements', '681': 'Amortissements'
    '62'     : 'Services_Ext',   '63' : 'Services_Ext'
    'REVENUE': 'CA_Produits',    'COGS': 'Achats'
    'WAGES'  : 'Masse_Salariale','DEPR': 'Amortissements'}

def generer_gl_filiale(nom, params, n=500):
    comptes_locaux = {
        'PCG'     : ['70','707','600','601','641','645','68','62','63']
        'PCG_MA'  : ['70','707','600','601','641','645','68','62','63']
        'SYSCOHADA': ['70','707','600','601','641','645','68','62','63']
        'IFRS'    : ['REVENUE','COGS','WAGES','DEPR']
    }
    comptes = comptes_locaux[params['plan']]
    return pd.DataFrame({
        'filiale'       : nom
        'date'          : pd.date_range('2024-01-01', periods=n, freq='D')…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'compte_local'  : np.random.choice(comptes, n)
        'montant_local' : np.random.lognormal(8, 1.5, n) *
