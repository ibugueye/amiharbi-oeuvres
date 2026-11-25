# ─────────────────────────────────────────────────────────────────
# Code 47 / Secteur 2 — Python 3
# [▶  Exemple]  Pipeline Bronze → Silver → Gold
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  4 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from pathlib import Path
import json
from datetime import datetime

# ─── Simulation ingestion Bronze (données brutes PMS/ERP) ───────
np.random.seed(42)
BRONZE_PATH = Path('/tmp/lakehouse/bronze')
SILVER_PATH = Path('/tmp/lakehouse/silver')
GOLD_PATH   = Path('/tmp/lakehouse/gold')
for p in [BRONZE_PATH, SILVER_PATH, GOLD_PATH]:
p.mkdir(parents=True, exis…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # Bronze : données brutes transactions (avec anomalies intentionnelles) n = 5000 raw_transactions = pd.DataFrame({
    'txn_id'     : [f'TXN{i:06d}' for i in range(n)],
    'client_id'  : [f'CLI{np.random.randint(1,501):04d}' for _ in range(n)…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'montant_str': [str(round(abs(np.random.lognormal(4,1.5)),2)) if np.ra…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                    else 'N/A' for _ in range(n)],  # 2% NaN
    'devise'     : np.random.choice(['EUR','USD','GBP','INVALID','EUR','EU…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'timestamp'  : pd.date_range('2024-01-01', periods=n, freq='10min'),
