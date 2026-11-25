# ─────────────────────────────────────────────────────────────────
# Code 55 / Secteur 10 — Python 3
# [▶  Exemple]  LSTM TensorFlow pour prévision cash-flows
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install tensorflow
import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout, BatchNormalizati…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_absolute_percentage_error

tf.random.set_seed(42); np.random.seed(42)

# ─── Série temporelle de cash-flows simulée ────────────────────
n = 1000
t = np.arange(n)
cf = (50000 + 2000*np.sin(2*np.pi*t/252)  # cycle annuel
     + 500*np.sin(2*np.pi*t/5)             # cycle hebdomadaire
     + 0.002*t*t                             # tendance quadratique
     + np.random.normal(0, 3000, n))         # bruit

# ─── Préparation séquences (window=30, horizon=5) ─────────────
WINDOW, HORIZON = 30, 5
scaler = MinMaxScaler()
cf_sc  = scaler.fit_transform(cf.reshape(-1,1)).flatten()

def creer_sequences(serie, window, horizon):
    X, y = [], []
    for i in range(len(serie)-window-horizon+1):
