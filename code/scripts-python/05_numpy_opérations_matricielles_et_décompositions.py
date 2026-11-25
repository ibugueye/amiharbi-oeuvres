# ─────────────────────────────────────────────────────────────────
# Code 50 / Secteur 5 — Python 3
# [▶  Exemple]  NumPy : opérations matricielles et décompositions
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────

import numpy as np
from numpy.linalg import eig, svd, inv, cholesky

# ─── Décomposition de la matrice de covariance ────────────────
# Matrice de covariance d'un portefeuille 5 actifs
np.random.seed(42)
n = 5
# Générer une matrice de corrélation valide (définie positive)
A = np.random.randn(n,n)
corr = A @ A.T
corr /= np.sqrt(np.outer(np.diag(corr), np.diag(corr)))
