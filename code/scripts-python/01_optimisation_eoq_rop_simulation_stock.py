# ─────────────────────────────────────────────────────────────────
# Code 10 / Secteur 1 — Python 3
# [▶  Exemple]  Optimisation EOQ + ROP + simulation stock
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from scipy.stats import norm

# ─── Paramètres d'un SKU boisson (bouteilles) ──────────────────
D_annuel     = 52_000      # demande annuelle (unités)
K_commande   = 85          # coût fixe par commande (€)
h_stockage   = 0.40        # coût de stockage annuel (€/unité)
DELAI        = 7           # délai fournisseur (jours)
PRIX_VENTE   = 2.50        # prix de vente unitaire
COUT_RUPTURE = 0.80        # marge perdue par rupture (€/unité)
SERVICE_CIBLE= 0.97        # taux de service cible

D_jour   = D_annuel / 365
sigma_d  = D_jour * 0.25   # volatilité journalière (25% du flux)
z        = norm.ppf(SERVICE_CIBLE)

# ─── EOQ et stock de sécurité ──────────────────────────────────
EOQ      = np.sqrt(2 * D_annuel * K_commande / h_stockage)
SS       = z * sigma_d * np.sqrt(DELAI)           # stock de
sécurité
ROP      = D_jour * DELAI + SS                    # point de réappro
N_cmds   = D_annuel / EOQ                         # nb commandes/an
cout_tot = K_commande*N_cmds + h_stockage*(EOQ/2 + SS)  # coût total
annuel

print('--- Paramètres optimaux ---')
print(f'EOQ (qté optimale)  : {EOQ:.0f} unités')
print(f'Stock de sécurité   : {SS:.0f} unités ({SS/D_jour:.1f} jours)')
print(f'Point de réappro    : {ROP:.0f} unités')
print(f'Nb commandes/an     : {N_cmds:.1f}')
print(f'Coût total annuel   : {cout_tot:,.0f} €')

# ─── Simulation Monte Carlo : évaluation du taux de service ─────
np.random.seed(42)
N_SIM, N_JOURS = 1000, 365
stock_init = ROP + EOQ

ruptues_tot = 0
for sim in range(N_SIM):
    stock = stock_init
    commande_en_cours = False
    jours_rupture = 0
    for j in range(N_JOURS):
        demande_j = max(0, np.random.normal(D_jour, sigma_d))
        if stock >= demande_j:
            stock -= demande_j
        else:
            jours_rupture += 1
            stock = 0
        if stock <= ROP and not commande_en_cours:
            commande_en_cours = True
            livraison_j = j + int(np.random.normal(DELAI, 1.5))
        if commande_en_cours and j == livraison_j if 'livraison_j'
in dir(…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
            stock += EOQ
            commande_en_cours = False
    ruptues_tot += jours_rupture
 taux_service_sim = 1 - ruptues_tot / (N_SIM * N_JOURS) print(f'\ Taux de service simulé : {taux_service_sim:.2%}',
      f'(cible : {SERVICE_CIBLE:.0%})')
