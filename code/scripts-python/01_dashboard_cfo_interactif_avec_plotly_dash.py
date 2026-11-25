# ─────────────────────────────────────────────────────────────────
# Code 56 / Secteur 1 — Python 3
# [▶  Exemple]  Dashboard CFO interactif avec Plotly Dash
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  9 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install dash plotly pandas numpy
import dash
from dash import dcc, html, Input, Output, callback
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.express as px
import pandas as pd
import numpy as np

# ─── Données de démonstration ─────────────────────────────────
np.random.seed(42)
mois = ['Jan','Fév','Mar','Avr','Mai','Jun','Jul','Aoû','Sep','Oct','Nov',… n = len(mois)  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 data = {
    'mois'        : mois
    'ca_reel'     : [4.2,4.5,5.1,4.8,5.3,5.8,6.1,5.2,5.7,6.2,6.5,7.1]
    'ca_budget'   : [4.0,4.3,4.8,5.0,5.2,5.5,5.8,5.0,5.5,6.0,6.3,7.0]
    'ca_n1'       : [3.8,4.0,4.5,4.3,4.7,5.0,5.4,4.8,5.1,5.6,5.9,6.4]
    'ebitda_reel' : [0.84,0.92,1.07,0.96,1.11,1.22,1.28,1.04,1.20,1.30,1.3…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'ebitda_pct'  : [20,20.4,21,20,20.9,21,21,20,21,21,20.9,21]
    'cash_fin'    : [8.2,7.8,9.1,8.5,9.3,10.2,11.0,9.8,10.5,11.2,10.8,12.1]
    'dso'         : [42,40,38,41,39,37,36,40,38,36,35,34]} df = pd.DataFrame(data)
 COULEURS = {'reel':'#2E5FA3', 'budget':'#C9A84C', 'n1':'#AAAAAA'
            'positif':'#27AE60', 'negatif':'#E74C3C', 'fond':'#F8FAFF'}
 # ─── Indicateurs synthétiques (KPI cards) ───────────────────── ca_ytd    = sum(df.ca_reel) bud_ytd   = sum(df.ca_budget) ecart_ytd = ca_ytd - bud_ytd ecart_pct = ecart_ytd / bud_ytd * 100
 # ─── Layout Dash ────────────────────────────────────────────── app = dash.Dash(__name__)
 def kpi_card(titre, valeur, sous_valeur, couleur='#27AE60'):
    return html.Div([
        html.P(titre, style={'color':'#888','fontSize':'12px','margin':'0'…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        html.H3(valeur, style={'color':'#1A2C5B','margin':'4px 0','fontSiz…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        html.P(sous_valeur, style={'color':couleur,'fontSize':'12px','marg…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ], style={'background':'white','padding':'16px','borderRadius':'8px'
              'boxShadow':'0 2px 8px rgba(0,0,0,0.08)'
              'borderTop':f'3px solid {couleur}'})
 couleur_ecart = '#27AE60' if ecart_ytd >= 0 else '#E74C3C'
 app.layout = html.Div([
    # En-tête
    html.Div([
        html.H1('TABLEAU DE BORD CFO', style={'color':'white','margin':'0'…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        html.P('Pilotage de la Performance — Exercice 2024'
               style={'color':'#C9A84C','margin':'4px 0','fontSize':'13px'…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ], style={'background':'#1A2C5B','padding':'16px 24px'})

    # KPI Cards
    html.Div([
        kpi_card('CA YTD (M€)'
                 f'{ca_ytd:.1f} M€'
                 f'{ecart_pct:+.1f}% vs Budget'
                 couleur_ecart)
        kpi_card('EBITDA YTD'
                 f'{sum(df.ebitda_reel):.1f} M€'
                 f'Marge : {sum(df.ebitda_reel)/ca_ytd*100:.1f}%'
                 '#2E5FA3')
        kpi_card('Cash Position'
                 f'{df.cash_fin.iloc[-1]:.1f} M€'
                 f'DSO : {df.dso.iloc[-1]:.0f}j (-8j vs N-1)'
                 '#27AE60')
        kpi_card('Croissance CA'
                 f'{(ca_ytd/sum(df.ca_n1)-1)*100:.1f}%'
                 'vs même période N-1'
                 '#C9A84C')
    ], style={'display':'grid','gridTemplateColumns':'repeat(4,1fr)'
              'gap':'16px','padding':'16px 24px','background':COULEURS['fo…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

    # Graphiques principaux
    html.Div([
        dcc.Graph(id='graph-ca', style={'height':'320px'})
        dcc.Graph(id='graph-ebitda', style={'height':'320px'})
    ], style={'display':'grid','gridTemplateColumns':'1fr 1fr'
              'gap':'16px','padding':'0 24px 16px','background':COULEURS['…], style={'fontFamily':'Arial,sans-serif','background':COULEURS['fond']})  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 @app.callback(Output('graph-ca','figure')
              Output('graph-ebitda','figure')
              Input('graph-ca','id')) def update_graphs(_):
