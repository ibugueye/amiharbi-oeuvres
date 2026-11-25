# ─────────────────────────────────────────────────────────────────
# Code 63 / Secteur 3 — Python 3
# [▶  Exemple]  Agent IA generative pour l'analyse financiere
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  6 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# Demonstration : agent financier avec LLM + outils
# Architecture : LLM + SQL tool + Python tool + rapport tool

import anthropic
import duckdb
import pandas as pd
import numpy as np
import json

# ─── Dataset financier de demonstration ──────────────────────
np.random.seed(42)
n = 10_000
df_transactions = pd.DataFrame({
    'date'    : pd.date_range('2023-01-01', periods=n, freq='h'),
    'filiale' : np.random.choice(['Paris','Lyon','Bordeaux'], n),
    'produit' : np.random.choice(['Alpha','Beta','Gamma'], n),
    'ca'      : np.random.lognormal(5, 1.2, n).round(2),
    'marge'   : np.random.lognormal(4, 1.0, n).round(2),})

con = duckdb.connect()
con.register('transactions', df_transactions)

# ─── Definition des outils de l'agent ─────────────────────────
def executer_sql(requete: str) -> str:
    try:
        result = con.execute(requete).df()
        return result.to_string(index=False, max_rows=20)
    except Exception as e:
        return f'Erreur SQL: {str(e)}'

def calculer_statistiques(metrique: str, filiale: str = 'toutes') -> str:
    filtre = f"WHERE filiale = '{filiale}'" if filiale != 'toutes'
else ''
    q = f'SELECT {metrique}, COUNT(*) AS nb, ROUND(AVG({metrique}),2) AS m…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    q += f'ROUND(STDDEV({metrique}),2) AS sigma FROM transactions
{filtre}'
    try:
        return con.execute(q).df().to_string(index=False)
    except:
        return 'Metrique invalide'
 tools = [
    {
        'name': 'executer_sql',
        'description': 'Execute une requete SQL sur la base de transaction…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'input_schema': {
            'type': 'object',
            'properties': {'requete': {'type': 'string', 'description': 'R…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
            'required': ['requete']
        }
    },
    {
        'name': 'calculer_statistiques',
        'description': 'Calcule des statistiques descriptives pour une met…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'input_schema': {
            'type': 'object',
            'properties': {
                'metrique': {'type': 'string', 'enum': ['ca','marge']},
                'filiale': {'type': 'string', 'description': 'Paris, Lyon,…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
            },
            'required': ['metrique']
        }
    }]
 # ─── Agent financier (simulation sans API key reelle) ───────── # En production : utiliser votre cle Anthropic # client = anthropic.Anthropic(api_key='sk-ant-...')
 question = 'Quelle filiale a la meilleure marge moyenne ? Donne-moi aussi … print(f'Question : {question}')  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # Simulation de la reponse de l agent (demonstration du workflow) sql_genere = ''' SELECT filiale,
    ROUND(AVG(marge), 2) AS marge_moyenne,
    ROUND(STDDEV(marge), 2) AS marge_ecart_type,
    ROUND(AVG(marge)/NULLIF(STDDEV(marge),0), 2) AS ratio_sharpe,
    COUNT(*) AS nb_transactions FROM transactions GROUP BY filiale ORDER BY marge_moyenne DESC '''
 result = executer_sql(sql_genere) print('\ SQL genere par l agent :') print(sql_genere) print('\ Resultat :') print(result)
