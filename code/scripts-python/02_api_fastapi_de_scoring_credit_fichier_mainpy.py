# ─────────────────────────────────────────────────────────────────
# Code 2 / Secteur 2 — Python 3
# [▶  Exemple]  API FastAPI de scoring credit (fichier main.py)
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  10 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install fastapi uvicorn pydantic mlflow
# Lancer : uvicorn main:app --reload --port 8000

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, validator
from typing import Optional
import mlflow.pyfunc
import numpy as np
import pandas as pd
import time, logging, json
from datetime import datetime

# ─── Configuration logging ───────────────────────────────────
logging.basicConfig(level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

# ─── Chargement du modele depuis MLflow ──────────────────────
MODEL_URI = 'models:/ScoringCredit/Production'
# model = mlflow.pyfunc.load_model(MODEL_URI)  # en prod
# Pour la demo : modele XGBoost simule
import xgboost as xgb
from sklearn.datasets import make_classification
X_demo, y_demo = make_classification(n_samples=1000, n_features=8, random_… model_demo = xgb.XGBClassifier(n_estimators=50, random_state=42) model_demo.fit(X_demo, y_demo)  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── Schemas Pydantic (validation automatique) ──────────────── class DemandeScoring(BaseModel):
    age            : int   = Field(..., ge=18, le=100, description='Age du…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    revenus        : float = Field(..., gt=0, description='Revenus annuels…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    anciennete     : float = Field(..., ge=0, le=50, description='Annees e…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    nb_credits     : int   = Field(..., ge=0, le=20)
    taux_endet     : float = Field(..., ge=0, le=1, description='Taux ende…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    incidents      : int   = Field(..., ge=0, description='Incidents de pa…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    propriete      : int   = Field(..., ge=0, le=1, description='Proprieta…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    duree_relation : float = Field(..., ge=0, description='Anciennete rela…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    client_id      : Optional[str] = None

    @validator('taux_endet')
    def taux_raisonnable(cls, v):
        if v > 0.95:
            raise ValueError('Taux endettement > 95% invalide')
        return v
 class ReponseScoring(BaseModel):
    client_id         : Optional[str]
    probabilite_defaut: float
    score_credit      : int
    decision          : str
    niveau_risque     : str
    facteurs_principaux: list
    timestamp         : str
    latence_ms        : float
 # ─── Application FastAPI ───────────────────────────────────── app = FastAPI(
    title='API Scoring Credit',
    description='Scoring de probabilite de defaut — conforme RGPD Art.22',
    version='2.1.0',
    docs_url='/docs',)
 security = HTTPBearer() TOKENS_VALIDES = {'scoring-prod-token-2024', 'scoring-dev-token-2024'}
 def verifier_token(credentials: HTTPAuthorizationCredentials = Depends(sec…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    if credentials.credentials not in TOKENS_VALIDES:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail='Token invalide')
    return credentials.credentials
 @app.get('/health') def health_check():
    return {'status': 'healthy', 'model_version': '2.1.0', 'timestamp': da…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 @app.post('/score', response_model=ReponseScoring) async def scorer_demande(
    demande: DemandeScoring,
    token: str = Depends(verifier_token)):
    t_start = time.time()

    # Preparation features
    features = pd.DataFrame([{
        'age'         : demande.age,
        'revenus'     : demande.revenus,
        'anciennete'  : demande.anciennete,
        'nb_credits'  : demande.nb_credits,
