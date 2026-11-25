# ─────────────────────────────────────────────────────────────────
# Code 1 / Secteur 1 — Python 3
# [▶  Exemple]  MLflow : tracking complet d'une experience de scoring credit
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install mlflow scikit-learn xgboost pandas numpy
import mlflow
import mlflow.xgboost
import mlflow.sklearn
from mlflow.models import infer_signature
import xgboost as xgb
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split, StratifiedKFold
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.preprocessing import StandardScaler
import json, os
import warnings; warnings.filterwarnings('ignore')

np.random.seed(42)
N = 10_000

# ─── Dataset scoring credit ──────────────────────────────────
df = pd.DataFrame({
    'age'          : np.random.randint(18, 75, N),
    'revenus'      : np.random.lognormal(10.4, 0.6, N),
    'anciennete'   : np.random.exponential(6, N).clip(0, 40),
    'nb_credits'   : np.random.poisson(2, N),
    'taux_endet'   : np.random.beta(2.5, 6, N),
    'incidents'    : np.random.poisson(0.25, N),
    'propriete'    : np.random.binomial(1, 0.4, N),
    'duree_rel'    : np.random.exponential(5, N).clip(0, 35),})
log_odds = (-2.5 + 0.3*df['taux_endet']*5 + 0.6*df['incidents']
            - 0.3*df['propriete'] + np.random.randn(N)*0.4)
df['defaut'] = (1/(1+np.exp(-log_odds)) > np.random.random(N)).astype(int)
features = [c for c in df.columns if c != 'defaut']
X, y = df[features], df['defaut']
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2,
                                            stratify=y, random_state=42)

# ─── Configuration MLflow ────────────────────────────────────
mlflow.set_tracking_uri('sqlite:///mlflow_scoring.db')
mlflow.set_experiment('scoring_credit_v2')

# ─── Experience 1 : XGBoost avec hyperparams standards ────────
params_v1 = {
    'n_estimators': 200, 'max_depth': 5,
    'learning_rate': 0.05, 'subsample': 0.8,
    'colsample_bytree': 0.8, 'scale_pos_weight': (y==0).sum()/(y==1).sum(),
    'random_state': 42}

with mlflow.start_run(run_name='xgb_baseline') as run:
    # Tracking automatique XGBoost
    mlflow.xgboost.autolog(log_model_signatures=True)

    model = xgb.XGBClassifier(**params_v1)
    model.fit(X_tr, y_tr,
              eval_set=[(X_te, y_te)],
              verbose=False)

    # Metriques personnalisees
    y_proba = model.predict_proba(X_te)[:,1]
    auc    = roc_auc_score(y_te, y_proba)
    auprc  = average_precision_score(y_te, y_proba)
    gini   = 2*auc - 1

    mlflow.log_metrics({'auc_roc': auc, 'auprc': auprc, 'gini': gini})

    # Artefacts : feature importance, rapport de validation
    fi = pd.Series(model.feature_importances_, index=features).sort_values…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    fi.to_csv('/tmp/feature_importance.csv')
    mlflow.log_artifact('/tmp/feature_importance.csv')

    # Metadata metier
    mlflow.set_tags({
        'modele_type'     : 'scoring_credit',
        'reglementation'  : 'Bale_IV',
        'validateur'      : 'equipe_risques',
        'date_donnees'    : '2024-01-01_2024-12-31',
        'n_train'         : len(X_tr),
        'taux_defaut_train': f'{y_tr.mean():.2%}',
    })

    # Enregistrement modele avec signature
    signature = infer_signature(X_te, y_proba)
    mlflow.xgboost.log_model(model, 'modele_scoring',
                              signature=signature,
                              registered_model_name='ScoringCredit')

    run_id_v1 = run.info.run_id
    print(f'Run ID       : {run_id_v1}')
    print(f'AUC-ROC      : {auc:.4f}')
    print(f'Gini         : {gini:.4f}')
