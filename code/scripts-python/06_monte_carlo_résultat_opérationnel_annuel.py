# ─────────────────────────────────────────────────────────────────
# Code 19 / Secteur 6 — Python 3
# [▶  Exemple]  Monte Carlo : résultat opérationnel annuel
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from scipy import stats

np.random.seed(2024)
N_SIM = 100_000

# ─── Paramètres hôtel de référence ──────────────────────────────
CHAMBRES       = 80
JOURS_ANNEE    = 365
NUITS_DISPO    = CHAMBRES * JOURS_ANNEE  # 29 200

# ─── Distributions des variables incertaines ────────────────────
# Taux d'occupation annuel : loi bêta (naturellement bornée 0-1)
TO_MU, TO_SIGMA = 0.74, 0.08
TO_ALPHA = TO_MU*(TO_MU*(1-TO_MU)/TO_SIGMA**2 - 1)
TO_BETA  = (1-TO_MU)*(TO_MU*(1-TO_MU)/TO_SIGMA**2 - 1)

# ADR : loi log-normale (garantit positivité)
ADR_MU, ADR_SIGMA = 135, 18
ADR_LN_MU  = np.log(ADR_MU**2 / np.sqrt(ADR_MU**2 + ADR_SIGMA**2))
ADR_LN_SIG = np.sqrt(np.log(1 + ADR_SIGMA**2/ADR_MU**2))

# Mix revenus (restauration, spa, etc.) : % du CA hébergement
MIX_REV_MU, MIX_REV_SIGMA = 0.28, 0.05  # autres revenus = 28% du CA
héber…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

# Coûts variables par chambre occupée
CPOR_MU, CPOR_SIGMA = 55, 8  # €/nuit vendue

# Charges fixes annuelles (loyer, amortissements, frais siège)
FIXES_MU, FIXES_SIGMA = 1_500_000, 120_000  # €

# Chocs exogènes (probabilité et amplitude)
PROBA_CHOC = 0.08  # 8% de chance d'un choc négatif (pandémie, etc.)
CHOC_AMPLITUDE = 0.30  # choc = -30% TO et -20% ADR

# ─── Simulation ─────────────────────────────────────────────────
resultats = []

for _ in range(N_SIM):
    # Tirage des variables
    to   = stats.beta.rvs(TO_ALPHA, TO_BETA)
    adr  = stats.lognorm.rvs(ADR_LN_SIG, scale=np.exp(ADR_LN_MU))
    mix  = np.random.normal(MIX_REV_MU, MIX_REV_SIGMA)
    cpor = np.random.normal(CPOR_MU, CPOR_SIGMA)
    fixes= np.random.normal(FIXES_MU, FIXES_SIGMA)

    # Choc exogène (bernoulli)
    if np.random.random() < PROBA_CHOC:
        to  *= (1 - CHOC_AMPLITUDE)
        adr *= (1 - 0.20)

    # Compte de résultat
    nuits_vendues = NUITS_DISPO * max(0, min(1, to))
    ca_hebergement= nuits_vendues * max(50, adr)
    ca_autres     = ca_hebergement * max(0, mix)
    ca_total      = ca_hebergement + ca_autres

    cv_total      = nuits_vendues * max(30, cpor)
    commissions   = ca_hebergement * 0.12  # coût distribution moyen
    charges_fixes = max(1_000_000, fixes)

    ebitda = ca_total - cv_total - commissions - charges_fixes
    resultats.append({
        'to': to, 'adr': adr, 'revpar': adr*to,
        'ca_total': ca_total, 'ebitda': ebitda
    })

df_mc = pd.DataFrame(resultats)

# ─── Rapport de risque ──────────────────────────────────────────
print('╔══════════════════════════════════════════════════════════╗')
print('║  RAPPORT MONTE CARLO — RISQUES HÔTELIERS ANNUELS        ║')
print('╠══════════════════════════════════════════════════════════╣')

for label, serie in [('TO annuel (%)', df_mc['to']*100),
