# ─────────────────────────────────────────────────────────────────
# Code 54 / Secteur 9 — Python 3
# [▶  Exemple]  ARIMA, STL + Prophet comparatif
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from statsmodels.tsa.stattools import adfuller, acf, pacf
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import STL
from prophet import Prophet
from sklearn.metrics import mean_absolute_percentage_error
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
n = 730  # 2 ans de données journalières
dates = pd.date_range('2023-01-01', periods=n, freq='D')
t = np.arange(n)

# ─── Série financière simulée : CA journalier ──────────────────
tendance  = 10000 + 5*t
saison_an = 1500*np.sin(2*np.pi*t/365 - np.pi/2)
saison_sem= 800*(pd.DatetimeIndex(dates).dayofweek>=4).astype(float)
bruit     = np.random.normal(0, 600, n)
ca        = tendance + saison_an + saison_sem + bruit

serie = pd.Series(ca, index=dates)
train = serie[:'2024-06-30']
test  = serie['2024-07-01':]
h     = len(test)

# ─── Test ADF ─────────────────────────────────────────────────
adf_res = adfuller(train, autolag='AIC')
print(f'ADF stat={adf_res[0]:.3f}, p-value={adf_res[1]:.4f}',
      '→ Stationnaire' if adf_res[1]<0.05 else '→ NON stationnaire')

# ─── Modèle ARIMA ─────────────────────────────────────────────
from pmdarima import auto_arima
arima_model = auto_arima(train, seasonal=True, m=7,  # saisonnalité 7j
    stepwise=True, suppress_warnings=True, error_action='ignore')
arima_fc = arima_model.predict(n_periods=h)
mape_arima = mean_absolute_percentage_error(test, arima_fc)*100
print(f'ARIMA{arima_model.order}x{arima_model.seasonal_order} — MAPE: {map…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── Décomposition STL ──────────────────────────────────────── stl = STL(train, period=7, seasonal=13) stl_res = stl.fit() print(f'\ STL — Force saisonnalité : {1 - stl_res.resid.var()/(stl_res.seasonal+stl_… print(f'STL — Force tendance     : {1 - stl_res.resid.var()/(stl_res.trend…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── Prophet ───────────────────────────────────────────────── df_prophet = pd.DataFrame({'ds':dates,'y':ca}) m = Prophet(yearly_seasonality=True, weekly_seasonality=True,
            changepoint_prior_scale=0.05)
