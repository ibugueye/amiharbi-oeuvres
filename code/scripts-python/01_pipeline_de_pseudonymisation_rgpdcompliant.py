# ─────────────────────────────────────────────────────────────────
# Code 46 / Secteur 1 — Python 3
# [▶  Exemple]  Pipeline de pseudonymisation RGPD-compliant
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import hashlib, hmac, os
from cryptography.fernet import Fernet

# ─── Génération d'une clé de chiffrement sécurisée ─────────────
# En production : stocker dans un vault (HashiCorp Vault, AWS KMS)
CLE_HMAC    = os.urandom(32)         # Clé pour pseudonymisation
CLE_FERNET  = Fernet.generate_key()  # Clé pour chiffrement
réversible
cipher      = Fernet(CLE_FERNET)

def pseudonymiser_id(valeur: str) -> str:
    # HMAC-SHA256 : deterministe mais irreversible sans la cle
    return hmac.new(CLE_HMAC, valeur.encode(), hashlib.sha256).hexdigest()…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

def chiffrer(valeur: str) -> str:
    # Chiffrement reversible (pour donnees),
    return cipher.encrypt(valeur.encode()).decode()

def dechiffrer(valeur: str) -> str:
    return cipher.decrypt(valeur.encode()).decode()

# ─── Données financières simulées ─────────────────────────────
clients = pd.DataFrame({
    'client_id'   : ['CLI001', 'CLI002', 'CLI003'],
    'nom'         : ['Martin Dupont', 'Sophie Chen', 'Ahmed Koné'],
    'iban'        : ['FR7630001007941234567890185', 'FR76...', 'FR76...'],
    'solde'       : [12450.50, 3200.00, 87340.75],
    'score_credit': [720, 580, 810],})

# ─── Pipeline de pseudonymisation ─────────────────────────────
df_pseudo = clients.copy()

# Identifiants directs : pseudonymisation irréversible
df_pseudo['client_id'] =
df_pseudo['client_id'].apply(pseudonymiser_id)
df_pseudo['nom']       = '[PSEUDONYMISÉ]'   # suppression totale

# Données sensibles réversibles : chiffrement
df_pseudo['iban'] = df_pseudo['iban'].apply(chiffrer)

# Données analytiques : conservation telle quelle pour les modèles
# (solde, score_credit — pas d'identification directe possible)

print('─── Données originales (accès restreint DPO) ───')
