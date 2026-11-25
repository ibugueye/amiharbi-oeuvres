# ─────────────────────────────────────────────────────────────────
# Code 9 / Secteur 9 — Python 3
# [▶  Exemple]  DAG Airflow de retraining conditionnel
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  5 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install apache-airflow apache-airflow-providers-http
# Ce code definit un DAG Airflow (fichier :
scoring_retraining_dag.py)

from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.dates import days_ago
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)

# ─── Fonctions du pipeline de retraining ─────────────────────
def verifier_drift(**context):
    """Verifie si le drift depasse le seuil -> decide si retraining"""
    import numpy as np
    # En production : lire depuis la base de monitoring
    drift_score = np.random.uniform(0, 0.5)  # simule
    auc_actuel  = np.random.uniform(0.68, 0.80)  # AUC en production

    context['ti'].xcom_push(key='drift_score', value=drift_score)
    context['ti'].xcom_push(key='auc_actuel', value=auc_actuel)

    logger.info(f'Drift score: {drift_score:.3f} | AUC actuel: {auc_actuel…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

    if drift_score > 0.30 or auc_actuel < 0.72:
        logger.warning('Seuil de retraining atteint -> lancement')
        return 'retrainer_modele'
    else:
        logger.info('Modele stable -> pas de retraining')
        return 'modele_stable'
 def retrainer_modele(**context):
    """Reentraine le modele sur les 6 derniers mois de donnees"""
    import mlflow
    import xgboost as xgb
    import numpy as np
    import pandas as pd
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import roc_auc_score

    logger.info('Chargement nouvelles donnees (6 derniers mois)...')
    # En prod : SELECT * FROM transactions WHERE date >= NOW() - INTERVAL …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    np.random.seed(int(pd.Timestamp.now().timestamp()) % 10000)
    N = 15000
    X = np.random.randn(N, 8)
    y = (np.random.random(N) < 0.10).astype(int)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratif…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

    mlflow.set_experiment('scoring_credit_retraining')
    with mlflow.start_run(run_name=f'retraining_{pd.Timestamp.now().strfti…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        model = xgb.XGBClassifier(n_estimators=300, max_depth=5,
 scale_pos_weight=(y==0).sum()/(y==1).s…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                                    random_state=42)
        model.fit(X_tr, y_tr)
