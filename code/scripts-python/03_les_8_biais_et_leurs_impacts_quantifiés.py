# ─────────────────────────────────────────────────────────────────
# Code 35 / Secteur 3 — Python 3
# [▶  Exemple]  Les 8 biais et leurs impacts quantifiés
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd

# ─── Simulation des 8 biais comportementaux en finance ─────────

biais_data = {
    'Biais': [
        '1. Ancrage',
        '2. Surconfiance',
        '3. Biais de confirmation',
        '4. Aversion aux pertes (λ=2.25)',
        '5. Biais rétrospectif',
        '6. Escalade de l\'engagement',
        '7. Effet de dotation',
        '8. Heuristique de disponibilité',
    ],
    'Contexte financier': [
        'Prévision budgétaire ancrée sur N-1 (trop peu révisée)',
        'Intervalles de confiance trop étroits (>80% des cas)',
        'Sélection de données validant les hypothèses existantes',
        'Refus de matérialiser des pertes latentes (vendre un actif perdan…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'Impression d\'avoir "su" ex-ante ce qui s\'est passé',
        'Continuer d\'investir dans un projet déficitaire',
        'Valoriser plus un actif que l\'on possède qu\'un actif identique',
        'Surévaluer les risques récents (post-COVID, post-2008)',
    ],
    'Impact estimé': [
        '15-25% de sous-révision des prévisions',
        '60-80% des intervalles prédits sont trop étroits',
        '30-40% de biais dans la sélection des données',
        '2.25x plus de sensibilité à la perte qu\'au gain',
        'Attribution causale erronée dans 70% des post-mortems',
        'Perte additionnelle de 20-40% sur les projets abandonnés tard',
        'Prix de vente demandé 50-100% supérieur au prix d\'achat',
        'Surévaluation du risque systémique de 200-400% post-crise',
    ],
    'Débiaisage': [
        'Forecasting outside view + analyse de la base rate',
        'Calibration explicite + scoring de Brier',
        'Pre-mortem + double-aveugle sur les données',
        'Règles de stop-loss automatiques + seuils prédéfinis',
        'Documentation des décisions en temps réel (decision log)',
        'Kill criteria définis ex-ante + comité de revue externe',
        'Test de remplacement : "l\'achèterais-je à ce prix ?"',
        'Calibration sur longue période + base rate historique',
    ]}
 df_biais = pd.DataFrame(biais_data) print('=== 8 BIAIS COMPORTEMENTAUX CRITIQUES DU CONTRÔLEUR ===') for _, row in df_biais.iterrows():
    print(f'\ {row["Biais"]}')
    print(f'  Contexte : {row["Contexte financier"]}')
    print(f'  Impact   : {row["Impact estimé"]}')
    print(f'  Solution : {row["Débiaisage"]}')
 # ─── Simulation de l'aversion aux pertes sur décision VAN ────── print('\ === SIMULATION : AVERSION AUX PERTES SUR DÉCISION D\'INVESTISSEMENT ===') lambda_loss = 2.25  # coefficient d'aversion aux pertes Kahneman-Tversky
 def valeur_subjective(x, lambda_=lambda_loss, alpha=0.88):
    if x >= 0:
        return x**alpha
    else:
        return -lambda_ * (-x)**alpha
 scenarios = {
    'Investissement A (VAN=+5M€ sûr)': [(5, 1.0)],
    'Investissement B (VAN aléatoire)': [(12, 0.5), (-2, 0.5)],
    'Investissement C (abandon projet à -3M€)': [(-3, 1.0)],
    'Investissement D (continuer projet, esp=0)': [(5, 0.5), (-5, 0.5)],}
 for nom, distrib in scenarios.items():
    van_classique = sum(p*v for v,p in distrib)
    valeur_prospect = sum(p*valeur_subjective(v) for v,p in distrib)
    print(f'\ {nom}')
    print(f'  VAN classique      : {van_classique:+.1f} M€')
    print(f'  Valeur subjective  : {valeur_prospect:+.3f} (unitless)')
    prefere = 'ACCEPTÉ' if valeur_prospect > 0 else 'REFUSÉ (biais
comport…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    print(f'  Décision baisée    : {prefere}')
