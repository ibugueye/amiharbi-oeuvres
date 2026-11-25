# ─────────────────────────────────────────────────────────────────
# Code 48 / Secteur 3 — Python 3
# [▶  Exemple]  Validation qualité données financières
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

# pip install great-expectations
import great_expectations as gx
import pandas as pd
import numpy as np

# ─── Dataset financier de test ─────────────────────────────────
np.random.seed(42)
n = 1000
df = pd.DataFrame({
    'transaction_id': range(1, n+1),
    'montant'       : np.random.lognormal(5, 1.5, n).round(2),
    'devise'        : np.random.choice(['EUR','USD','GBP','CHF'], n,
