# ─────────────────────────────────────────────────────────────────
# Code 37 / Secteur 5 — Python 3
# [▶  Exemple]  Stratégie d'appels d'offres (enchère scellée premier prix)
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
from scipy.stats import uniform

# ─── Enchère scellée premier prix : n soumissionnaires ─────────
# Valeurs privées iid sur [0, 100] (coûts de revient des soumissionnaires)
# Stratégie d'équilibre bayésien : offre = v * (n-1)/n
# où v = valeur privée, n = nombre de soumissionnaires

np.random.seed(42)
N_SIM = 100_000

print('=== STRATÉGIE OPTIMALE D\'ENCHÈRE SCELLÉE ===')
print(f'{"n soumissionnaires":<22} {"Offre/Valeur":>14} {"Surplus espéré":…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 for n in [2, 3, 5, 8, 12]:
    # Simuler les valeurs privées
    valeurs = uniform(0, 100).rvs(size=(N_SIM, n))
    v_propre = valeurs[:, 0]  # notre valeur privée

    # Stratégie d'équilibre : offre = v * (n-1)/n
    offre_opt = v_propre * (n-1) / n

    # On gagne si notre offre est la plus basse (minimisation de coût)
    offres_concurrents = valeurs[:, 1:] * (n-1) / n
    on_gagne = np.all(offre_opt[:, None] < offres_concurrents, axis=1)

    surplus_moyen = np.mean((v_propre - offre_opt) * on_gagne)
    ratio_offre_valeur = np.mean(offre_opt / v_propre)

    print(f'{n:<22} {ratio_offre_valeur:>13.1%} {surplus_moyen:>15.2f}')
 print('\ Interprétation : avec 2 soumissionnaires, proposer 50% de sa valeur.') print('Avec 12 soumissionnaires, proposer 92% de sa valeur (marges très co… print('L\'acheteur : inviter plus de soumissionnaires → baisse des prix ga…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
