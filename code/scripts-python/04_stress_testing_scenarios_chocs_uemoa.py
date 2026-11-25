# ─────────────────────────────────────────────────────────────────
# Code 27 / Secteur 4 — Python 3
# [▶  Exemple]  Stress testing scenarios chocs UEMOA
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  6 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from scipy.stats import norm

np.random.seed(42)
N_SIM = 50_000
N_MOIS = 24

# ─── Parametres macro UEMOA (calibres sur donnees BCEAO 2015-2024) ─
params_base = {
    'croissance_pib_mu'    :  0.062,  # 6.2% annuel (moyenne UEMOA 2015-20…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'croissance_pib_sigma' :  0.025,
    'inflation_mu'         :  0.045,  # 4.5% inflation moyenne
    'inflation_sigma'      :  0.020,
    'taux_change_fcfa_eur' :  656,    # fixe parité CFA
    'prix_cacao_mu'        :  2800,   # USD/tonne
    'prix_cacao_sigma'     :   400,
    'diaspora_remit_pct_pib': 0.06,  # 6% PIB en moyenne UEMOA}
 # ─── Scenarios de stress ────────────────────────────────────── scenarios = {
    'Base'          : {'shock_pib':0,     'shock_cacao':0, 'shock_remit…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'Crise securite': {'shock_pib':-0.03, 'shock_cacao':0, 'shock_remit…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'Chute cacao'   : {'shock_pib':-0.01, 'shock_cacao':-0.40,'shock_remit…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'Crise globale' : {'shock_pib':-0.04, 'shock_cacao':-0.30,'shock_remit…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'Scenario 2020' : {'shock_pib':-0.02, 'shock_cacao':-0.20,'shock_remit…}  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # Portefeuille de credit banque regionale ENCOURS_TOTAL   = 500_000  # M FCFA EXPOSITION_AGRI = 0.35     # 35% exposition agriculture/cacao EXPOSITION_PME  = 0.45     # 45% PME dependantes economie locale
 print('=== STRESS TEST MACROECONOMIQUE — BILAN BANQUE REGIONALE UEMOA ===') resultats = {} for nom_scenario, chocs in scenarios.items():
    pertes_sim = []

    for sim in range(N_SIM):
        # Variables macro stochastiques
        pib_growth = np.random.normal(
            params_base['croissance_pib_mu'] + chocs['shock_pib'],
            params_base['croissance_pib_sigma']
        )
        prix_cacao = max(500, np.random.normal(
