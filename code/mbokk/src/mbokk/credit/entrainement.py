"""Construire, évaluer et surveiller la grille de score (chapitre 16).

Ce module tourne dans l'entrepôt, chez les data scientists. Il produit un fichier
JSON que le service de crédit charge après validation. Il n'est jamais importé par
le service en production."""
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

PDO = 20            # points pour doubler les chances de remboursement
BASE = 600          # score correspondant à…
COTE_BASE = 50      # … 50 remboursements pour 1 défaut


def classes(x: pd.Series, nb: int = 5) -> list[float]:
    """Bornes de classes à effectifs à peu près égaux (valeurs manquantes à part)."""
    q = x.dropna().quantile(np.linspace(0, 1, nb + 1)[1:-1]).round(3)
    return sorted(set(float(v) for v in q))


def woe(x: pd.Series, y: pd.Series, bornes: list[float]) -> tuple[list[float], float, float]:
    """Poids de l'évidence de chaque classe : ln(part des bons / part des mauvais).

    Un lissage de 0,5 évite les logarithmes infinis dans une classe sans défaut.
    Renvoie aussi le WoE des valeurs manquantes et la valeur d'information (IV)."""
    c = pd.Series(np.searchsorted(bornes, x, side="left"), index=x.index).where(x.notna(), -1)
    bons, mauvais = (y == 0).sum(), (y == 1).sum()
    resultat, iv = {}, 0.0
    for k in list(range(len(bornes) + 1)) + [-1]:
        dans = c == k
        b, m = ((y == 0) & dans).sum() + 0.5, ((y == 1) & dans).sum() + 0.5
        pb, pm = b / (bons + 1), m / (mauvais + 1)
        resultat[k] = float(np.log(pb / pm))
        if dans.any():
            iv += (pb - pm) * resultat[k]
    return [resultat[k] for k in range(len(bornes) + 1)], resultat[-1], float(iv)


def transformer(x: pd.DataFrame, plan: dict[str, Any]) -> pd.DataFrame:
    out = {}
    for nom, (bornes, poids, manquant) in plan.items():
        c = np.searchsorted(bornes, x[nom].fillna(0), side="left")
        out[nom] = np.where(x[nom].isna(), manquant, np.asarray(poids)[c])
    return pd.DataFrame(out, index=x.index)


def entrainer(x: pd.DataFrame, y: pd.Series, variables: list[str], version: str,
              c: float = 1.0) -> tuple[dict[str, Any], pd.DataFrame]:
    """Renvoie la grille (dict prêt pour JSON) et le tableau des valeurs d'information."""
    plan, ivs = {}, []
    for nom in variables:
        bornes = classes(x[nom])
        poids, manquant, iv = woe(x[nom], y, bornes)
        plan[nom] = (bornes, poids, manquant)
        ivs.append((nom, round(iv, 3)))
    w = transformer(x, plan)
    modele = LogisticRegression(C=c, max_iter=1_000).fit(w, y)
    facteur = PDO / np.log(2)
    decalage = BASE - facteur * np.log(COTE_BASE)
    n = len(variables)
    a = float(modele.intercept_[0])
    grille: dict[str, Any] = {"version": version, "base": 0, "pdo": PDO, "variables": []}
    for nom, beta in zip(variables, modele.coef_[0], strict=True):
        bornes, poids, manquant = plan[nom]

        def pts(w_: float, beta: float = float(beta)) -> int:
            # ln(cote des bons) = -(a + somme beta*woe) ; chaque variable en porte sa part
            return int(round(facteur * (-(beta * w_) - a / n) + decalage / n))

        grille["variables"].append({"nom": nom, "bornes": bornes,
                                    "points": [pts(p) for p in poids], "manquant": pts(manquant)})
    iv = pd.DataFrame(ivs, columns=["variable", "iv"]).sort_values("iv", ascending=False)
    return grille, iv


# -- Mesures -------------------------------------------------------------------------------
def ks(y: pd.Series, score: pd.Series) -> float:
    """Écart maximal entre les répartitions des scores des bons et des mauvais."""
    d = pd.DataFrame({"y": y.to_numpy(), "s": score.to_numpy()}).sort_values("s")
    cb = (d["y"] == 0).cumsum() / (d["y"] == 0).sum()
    cm = (d["y"] == 1).cumsum() / (d["y"] == 1).sum()
    return float((cm - cb).abs().max())


def mesures(y: pd.Series, score: pd.Series) -> dict[str, float]:
    """Un score élevé doit vouloir dire « bon risque » : l'AUC se calcule sur -score."""
    auc = float(roc_auc_score(y, -score))
    return {"auc": round(auc, 3), "gini": round(2 * auc - 1, 3), "ks": round(ks(y, score), 3)}


def table_de_coupure(y: pd.Series, score: pd.Series, montant: pd.Series,
                     marge: float, perte_en_cas_de_defaut: float,
                     seuils: list[int]) -> pd.DataFrame:
    """Pour chaque seuil : part acceptée, défaut des acceptés, résultat pour 100 F prêtés."""
    lignes = []
    for s in seuils:
        ok = score >= s
        if ok.sum() == 0:
            continue
        defaut = float(y[ok].mean())
        m = montant[ok]
        gain = float((m * marge * (1 - y[ok])).sum() - (m * perte_en_cas_de_defaut * y[ok]).sum())
        lignes.append({"seuil": s, "acceptes": round(float(ok.mean()), 3),
                       "defaut": round(defaut, 3),
                       "resultat_pour_100F": round(100 * gain / float(m.sum()), 2)})
    return pd.DataFrame(lignes)


def psi(reference: pd.Series, actuel: pd.Series, bornes: list[float]) -> float:
    """Indice de stabilité de la population : la répartition des scores a-t-elle bougé ?
    Usage courant : < 0,1 stable ; 0,1 à 0,25 à surveiller ; > 0,25 à revoir."""
    r = np.bincount(np.searchsorted(bornes, reference), minlength=len(bornes) + 1) / len(reference)
    a = np.bincount(np.searchsorted(bornes, actuel), minlength=len(bornes) + 1) / len(actuel)
    r, a = np.clip(r, 1e-4, None), np.clip(a, 1e-4, None)
    return float(((a - r) * np.log(a / r)).sum())
