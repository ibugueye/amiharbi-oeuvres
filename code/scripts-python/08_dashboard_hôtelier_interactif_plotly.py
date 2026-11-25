# ─────────────────────────────────────────────────────────────────
# Code 21 / Secteur 8 — Python 3
# [▶  Exemple]  Dashboard hôtelier interactif (Plotly)
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  7 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install plotly
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np

# ─── Données dashboard ──────────────────────────────────────────
# (En production : connexion directe au PMS via API ou ETL)
np.random.seed(42)
dates_30 = pd.date_range('2024-11-01', periods=30, freq='D')

# Performance récente
revpar_reel   = [88, 92, 95, 90, 105, 128, 115, 82, 87, 94,
                 96, 98, 101, 99, 108, 135, 122, 89, 85, 91,
                 93, 97, 100, 103, 111, 138, 128, 91, 88, 94]
revpar_budget = [90]*30
revpar_n1     = [84, 88, 90, 86, 100, 122, 110, 79, 83, 90,
                 92, 94, 97, 95, 104, 130, 118, 85, 81, 87,
                 89, 93, 96, 99, 107, 132, 124, 87, 84, 90]

df_dash = pd.DataFrame({'date': dates_30,
                         'revpar_reel': revpar_reel,
                         'revpar_budget': revpar_budget,
                         'revpar_n1': revpar_n1})

# ─── Figure multi-graphiques ─────────────────────────────────────
fig = make_subplots(
    rows=2, cols=2,
    subplot_titles=['RevPAR Réel vs Budget vs N-1',
                    'Décomposition : TO et ADR',
                    'Indices Concurrentiels (RGI / MPI / ARI)',
                    'Projection EBITDA Annuel (Monte Carlo)'],
    vertical_spacing=0.12, horizontal_spacing=0.08)

# Graphique 1 : RevPAR vs benchmarks
fig.add_trace(go.Scatter(x=df_dash.date, y=df_dash.revpar_reel,
    name='RevPAR Réel', line=dict(color='#2E5FA3', width=2.5)), row=1, col… fig.add_trace(go.Scatter(x=df_dash.date, y=df_dash.revpar_budget,  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    name='Budget', line=dict(color='#C9A84C', width=1.5, dash='dash')), ro… fig.add_trace(go.Scatter(x=df_dash.date, y=df_dash.revpar_n1,  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    name='N-1', line=dict(color='#AAAAAA', width=1.5, dash='dot')), row=1,…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # Graphique 2 : Barres TO et ADR semaines = ['S44','S45','S46','S47','S48'] to_sem  = [0.74, 0.78, 0.82, 0.76, 0.88] adr_sem = [124, 129, 133, 127, 141] fig.add_trace(go.Bar(x=semaines, y=[t*100 for t in to_sem],
    name='TO (%)', marker_color='#2E5FA3', yaxis='y'), row=1, col=2) fig.add_trace(go.Scatter(x=semaines, y=adr_sem, name='ADR (€)',
    line=dict(color='#C9A84C', width=2), mode='lines+markers'), row=1, col…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # Graphique 3 : Indices STR (gauge-like bar) indices = ['MPI','ARI','RGI'] valeurs = [102.3, 105.8, 107.4] couleurs = ['#2E5FA3' if v>=100 else '#C0392B' for v in valeurs] fig.add_trace(go.Bar(x=indices, y=valeurs,
    marker_color=couleurs, name='Indices STR',
    text=[f'{v:.1f}' for v in valeurs], textposition='outside'), row=2, co… fig.add_hline(y=100, line_dash='dash', line_color='#888888',  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    annotation_text='Parité marché', row=2, col=1)
 # Graphique 4 : Distribution EBITDA Monte Carlo np.random.seed(42) ebitda_mc = np.random.normal(680_000, 150_000, 50_000) ebitda_mc = np.where(np.random.random(50_000)<0.08, ebitda_mc*0.4, ebitda_… fig.add_trace(go.Histogram(x=ebitda_mc/1000, nbinsx=80,  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    marker_color='#2E5FA3', opacity=0.75, name='EBITDA simulé (k€)'), row=…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
fig.add_vline(x=np.percentile(ebitda_mc,5)/1000,
    line_dash='dash', line_color='red', row=2, col=2,
    annotation_text='VaR 95%')
fig.add_vline(x=np.median(ebitda_mc)/1000,
    line_dash='dash', line_color='green', row=2, col=2,
    annotation_text='Médiane')

# Layout
fig.update_layout(
    title=dict(text='DASHBOARD CFO HÔTELIER — Tableau de Bord Exécutif',
               font=dict(size=18, color='#1A2C5B')),
    height=750, template='plotly_white',
    legend=dict(orientation='h', yanchor='bottom', y=-0.12))

# Sauvegarder
fig.write_html('dashboard_hotelier.html')
print('Dashboard sauvegardé : dashboard_hotelier.html')
print('→ Ouvrir dans un navigateur pour la version interactive')
