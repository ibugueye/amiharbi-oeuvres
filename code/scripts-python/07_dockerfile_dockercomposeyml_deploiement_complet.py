# ─────────────────────────────────────────────────────────────────
# Code 7 / Secteur 7 — Docker/Bash
# [▶  Exemple]  Dockerfile + docker-compose.yml — Deploiement complet
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  3 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# ─── Dockerfile ──────────────────────────────────────────────
# FROM python:3.11-slim
#
# WORKDIR /app
#
# # Dependances systeme minimales
# RUN apt-get update && apt-get install -y --no-install-recommends \
#     gcc libgomp1 && rm -rf /var/lib/apt/lists/*
#
# # Dependances Python
# COPY requirements.txt .
# RUN pip install --no-cache-dir -r requirements.txt
#
# # Code applicatif
# COPY main.py .
# COPY models/ ./models/
#
# # Utilisateur non-root (securite)
# RUN useradd -m -u 1000 scoring && chown -R scoring:scoring /app
# USER scoring
#
# EXPOSE 8000
# HEALTHCHECK --interval=30s --timeout=10s --start-period=5s \
#     CMD curl -f http://localhost:8000/health || exit 1
#
# CMD ['uvicorn', 'main:app', '--host', '0.0.0.0', '--port', '8000', '--wo…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

# ─── requirements.txt ────────────────────────────────────────
# fastapi==0.111.0
# uvicorn[standard]==0.30.0
# xgboost==2.0.3
# mlflow==2.13.0
# pandas==2.2.2
# numpy==1.26.4
# pydantic==2.7.0
# scikit-learn==1.4.2

# ─── docker-compose.yml ──────────────────────────────────────
# version: '3.8'
# services:
#   scoring-api:
#     build: .
#     ports:
#       - '8000:8000'
#     environment:
#       - MLFLOW_TRACKING_URI=http://mlflow:5000
#       - MODEL_URI=models:/ScoringCredit/Production
#     healthcheck:
#       test: ['CMD', 'curl', '-f', 'http://localhost:8000/health']
#       interval: 30s
#       retries: 3
#     restart: unless-stopped
#     deploy:
#       resources:
#         limits:
#           cpus: '2.0'
#           memory: 2G
#
#   mlflow:
#     image: ghcr.io/mlflow/mlflow:v2.13.0
#     ports:
#       - '5000:5000'
#     volumes:
#       - mlflow-data:/mlflow
#     command: mlflow server --host 0.0.0.0 --backend-store-uri sqlite:///…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
#
#   prometheus:
#     image: prom/prometheus:latest
#     volumes:
#       - ./prometheus.yml:/etc/prometheus/prometheus.yml
#     ports:
#       - '9090:9090'
#
# volumes:
#   mlflow-data:

# ─── Commandes de deploiement ────────────────────────────────
# docker build -t scoring-api:2.1.0 .
# docker-compose up -d
# docker-compose logs -f scoring-api

# Test de l'API deployee :
import requests, json
# r = requests.post('http://localhost:8000/score',
#     json={'age':35,'revenus':42000,'anciennete':8.5,
#           'nb_credits':2,'taux_endet':0.28,'incidents':0,
#           'propriete':1,'duree_relation':6,'client_id':'CLI_001'},
#     headers={'Authorization': 'Bearer scoring-prod-token-2024'})
# print(r.json())
print('Commandes Docker documentees — voir fichiers Dockerfile et docker-c…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
