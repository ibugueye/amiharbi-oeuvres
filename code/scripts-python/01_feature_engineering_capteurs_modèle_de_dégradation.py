# ─────────────────────────────────────────────────────────────────
# Code 13 / Secteur 1 — Python 3
# [▶  Exemple]  Feature engineering capteurs + modèle de dégradation
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  3 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from scipy import signal, stats
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import train_test_split

np.random.seed(42)

# ─── Simulation données capteurs : 50 machines sur 180 jours ────
N_MACHINES = 50
N_JOURS    = 180
FREQ_HZ    = 100  # 100 mesures/seconde
FENETRE_S  = 60   # features calculées sur fenêtre 60s

def simuler_machine(machine_id, panne_jour=None):
    records = []
    for jour in range(N_JOURS):
        # Dégradation progressive avant la panne
        if panne_jour and jour >= panne_jour - 30:
            degradation = (jour - (panne_jour-30)) / 30
        else:
            degradation = 0

        # Signaux capteurs sur 60s (valeurs agrégées)
        t = np.linspace(0, FENETRE_S, FREQ_HZ*FENETRE_S)
        vibration = (0.5 + 2*degradation) * np.random.randn(len(t)) + \
                    0.3*np.sin(2*np.pi*50*t)  # 50Hz + bruit
        temperature = 70 + 15*degradation +
np.random.randn(len(t))*2
        courant     = 10 + 8*degradation +
np.random.randn(len(t))*0.5

        # Features statistiques (feature engineering)
        def features_signal(sig, prefix):
            return {
                f'{prefix}_mean'     : np.mean(sig),
                f'{prefix}_std'      : np.std(sig),
                f'{prefix}_rms'      : np.sqrt(np.mean(sig**2)),
                f'{prefix}_kurtosis' : stats.kurtosis(sig),
                f'{prefix}_skew'     : stats.skew(sig),
                f'{prefix}_peak2peak': np.ptp(sig),
                f'{prefix}_crest'    : np.max(np.abs(sig))/np.sqrt(np.mean…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
            }

        feat = {'machine_id': machine_id, 'jour': jour}
        feat.update(features_signal(vibration, 'vib'))
        feat.update(features_signal(temperature, 'temp'))
        feat.update(features_signal(courant, 'crt'))

        # Label : panne dans les 7 prochains jours ?
        feat['panne_7j'] = 1 if (panne_jour and jour >= panne_jour-7
                                  and jour < panne_jour) else 0
        feat['is_panne'] = 1 if (panne_jour and jour == panne_jour) else 0
        records.append(feat)
    return pd.DataFrame(records)
 # Générer données : 30% des machines ont une panne dfs = [] for i in range(N_MACHINES):
    panne = np.random.randint(60, 170) if i < N_MACHINES*0.3 else None
    dfs.append(simuler_machine(i, panne)) df = pd.concat(dfs, ignore_index=True)
 print(f'Dataset : {len(df)} observations, {df.panne_7j.mean():.1%} en zone…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── Modèle prédictif ──────────────────────────────────────────── feat_cols = [c for c in df.columns if c not in ['machine_id','jour','panne… X, y = df[feat_cols], df['panne_7j']  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 X_tr,X_te,y_tr,y_te = train_test_split(X, y, test_size=0.2,
                                         stratify=y, random_state=42) sc = StandardScaler() X_tr_sc = sc.fit_transform(X_tr) X_te_sc = sc.transform(X_te)
 rf = RandomForestClassifier(n_estimators=200, max_depth=8,
    class_weight='balanced', random_state=42, n_jobs=-1) rf.fit(X_tr_sc, y_tr) y_proba = rf.predict_proba(X_te_sc)[:,1] y_pred  = (y_proba > 0.4).astype(int)
 print(f'AUC-ROC : {roc_auc_score(y_te, y_proba):.4f}')
