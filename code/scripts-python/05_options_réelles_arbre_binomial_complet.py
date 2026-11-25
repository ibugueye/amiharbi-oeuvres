# ─────────────────────────────────────────────────────────────────
# Code 43 / Secteur 5 — Python 3
# [▶  Exemple]  Options réelles : arbre binomial complet
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
import pandas as pd

def option_reelle_binomiale(S0, K, T, r, sigma, n_steps,
                             type_option='call', style='americaine'):
    """
    S0 : valeur actuelle du projet sous-jacent
    K  : coût d'investissement (prix d'exercice)
    T  : durée en années
    r  : taux sans risque
    sigma : volatilité du projet
    n_steps : nombre de périodes de l'arbre
    type_option : 'call' (option d'expansion) ou 'put' (option d'abandon)
    style : 'europeenne' ou 'americaine' (exercice anticipé
possible)
    """
    dt = T / n_steps
    u  = np.exp(sigma * np.sqrt(dt))
    d  = 1 / u
    p  = (np.exp(r*dt) - d) / (u - d)  # prob risque-neutre
    df = np.exp(-r*dt)                   # facteur d'actualisation

    # Construire les prix terminaux
