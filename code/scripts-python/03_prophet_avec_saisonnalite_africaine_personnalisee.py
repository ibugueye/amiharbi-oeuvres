# ─────────────────────────────────────────────────────────────────
# Code 26 / Secteur 3 — Python 3
# [▶  Exemple]  Prophet avec saisonnalite africaine personnalisee
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  4 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np
from prophet import Prophet
from prophet.make_holidays import make_holidays_df
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
dates = pd.date_range('2021-01-01', '2024-12-31', freq='D')
n = len(dates)
t = np.arange(n)

# ─── Simulation CA journalier : commerce general Senegal ────────
# Saisonnalites specifiques Afrique de l'Ouest

# 1. Cycle Ramadan (dates approx. 2021-2024)
ramadan_periodes = [
    ('2021-04-13', '2021-05-12'),
    ('2022-04-02', '2022-05-01'),
    ('2023-03-22', '2023-04-20'),
    ('2024-03-10', '2024-04-08'),]
ramadan_mask = np.zeros(n)
for debut, fin in ramadan_periodes:
    mask = (dates >= debut) & (dates <= fin)
    ramadan_mask[mask] = 1

# 2. Hivernage (saison des pluies juin-septembre)
mois = dates.month
hivernage_mask = ((mois >= 6) & (mois <= 9)).astype(float)

# 3. Fetes de fin d'annee / Tabaski (approximation)
tabaski_mask = np.zeros(n)
for annee in range(2021, 2025):
    debut_tabaski = pd.Timestamp(f'{annee}-07-{10 + (annee-2021)*11 % 28:0…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    for d in pd.date_range(debut_tabaski, periods=7):
        if d in dates:
            idx = dates.get_loc(d)
            tabaski_mask[idx] = 1
 # 4. Cycle agricole (recoltes arachide oct-dec : afflux de liquidites) recolte_mask = ((mois >= 10) & (mois <= 12)).astype(float) * 0.5
 # Construction de la serie CA ca = (
    500_000  # base journaliere
    + 100_000 * np.sin(2*np.pi*t/365)        # saisonnalite annuelle douce
    + 200_000 * ramadan_mask                  # pic Ramadan (+40% conso al…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    - 80_000  * hivernage_mask                # baisse hivernage (difficul…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    + 150_000 * tabaski_mask                  # pic Tabaski (habillement, …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    + 80_000  * recolte_mask                  # afflux recolte
    + np.random.normal(0, 40_000, n)          # bruit).clip(50_000)
 df_ca = pd.DataFrame({'ds': dates, 'y': ca})
 # ─── Prophet avec saisonnalites africaines ───────────────────── # Jours feries Senegal jours_feries_sn = pd.DataFrame({
    'holiday': [
        'Independance','Tabaski','Tamkharit','Maouloud',
        'Assomption','Toussaint','Noel','Jour_An'
    ],
    'ds': [
        '2024-04-04','2024-06-17','2024-07-15','2024-09-15',
        '2024-08-15','2024-11-01','2024-12-25','2024-01-01'
    ],
    'lower_window': [-1,-3,-1,-1,-1,-1,-3,-1],
    'upper_window': [ 1, 3, 1, 1, 1, 1, 1, 1],})
 m = Prophet(
    yearly_seasonality   = 10,  # Fourier order
    weekly_seasonality   = True,
    daily_seasonality    = False,
    changepoint_prior_scale = 0.1,
    seasonality_prior_scale = 20,
    holidays = jours_feries_sn,
    holidays_prior_scale = 30,  # forte influence fetes)
 # Ajouter saisonnalite Ramadan comme regresseur externe m.add_regressor('ramadan', standardize=False) m.add_regressor('hivernage', standardize=False) m.add_regressor('recolte_arachide', standardize=False)
 df_ca['ramadan']          = ramadan_mask df_ca['hivernage']        = hivernage_mask df_ca['recolte_arachide'] = recolte_mask
 train = df_ca[df_ca.ds < '2024-01-01']
