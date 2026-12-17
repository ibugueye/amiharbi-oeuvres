"""Règles, modèles et budget d'alertes (chapitre 17)."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest

from mbokk.fraude.variables import VARIABLES


# -- Règles du chapitre 6, sur la table des variables ---------------------------------------
def regle_compte_de_passage(t: pd.DataFrame, expediteurs_min: int = 5,
                            part_min: float = 0.9) -> pd.Series:
    return ((t["expediteurs_2j"] >= expediteurs_min) & (t["part_ressortie_2j"] >= part_min)
            ).astype(float)


def regle_fractionnement(t: pd.DataFrame, minimum: int = 3) -> pd.Series:
    return (t["depots_sous_seuil_3j"] >= minimum).astype(float)


def score_regles(t: pd.DataFrame) -> pd.Series:
    """Une règle déclenchée vaut 1 ; on départage par le nombre d'expéditeurs nouveaux."""
    base = np.maximum(regle_compte_de_passage(t), regle_fractionnement(t))
    return base + 0.001 * t["nouveaux_expediteurs_2j"]


# -- Modèles ------------------------------------------------------------------------------
def _x(t: pd.DataFrame) -> pd.DataFrame:
    """Les montants s'étalent sur plusieurs ordres de grandeur : on prend leur logarithme."""
    x = t[VARIABLES].astype(float).copy()
    for c in ["recus_2j", "envoyes_2j"]:
        x[c] = np.log1p(x[c])
    x["part_ressortie_2j"] = x["part_ressortie_2j"].clip(upper=5)
    return x


def isolement(apprentissage: pd.DataFrame, graine: int = 0) -> IsolationForest:
    """Sans étiquettes : ce qui est rare et facile à isoler paraît suspect."""
    actifs = apprentissage[apprentissage["operations_jour"] + apprentissage["recus_2j"] > 0]
    return IsolationForest(n_estimators=200, max_samples=4_096, random_state=graine).fit(
        _x(actifs))


def score_isolement(modele: IsolationForest, t: pd.DataFrame) -> pd.Series:
    return pd.Series(-modele.score_samples(_x(t)), index=t.index)


def supervise(apprentissage: pd.DataFrame, y: pd.Series,
              graine: int = 0) -> HistGradientBoostingClassifier:
    """Avec étiquettes : apprend la forme des fraudes déjà vues."""
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200,
                                          class_weight="balanced",
                                          random_state=graine).fit(_x(apprentissage), y)


def score_supervise(modele: HistGradientBoostingClassifier, t: pd.DataFrame) -> pd.Series:
    return pd.Series(modele.predict_proba(_x(t))[:, 1], index=t.index)


# -- Budget d'alertes ----------------------------------------------------------------------
def alertes(t: pd.DataFrame, score: pd.Series, par_jour: int,
            silence_jours: int = 7, minimum: float = 0.0) -> pd.DataFrame:
    """Chaque jour, les `par_jour` comptes les plus suspects, sauf ceux déjà signalés
    dans les `silence_jours` précédents : une alerte ouverte suffit par compte."""
    d = t[["client", "jour"]].assign(score=score.to_numpy())
    d = d[d["score"] > minimum].sort_values(["jour", "score"], ascending=[True, False])
    dernier: dict[str, pd.Timestamp] = {}
    retenues = []
    for jour, groupe in d.groupby("jour", sort=True):
        n = 0
        for client, s in zip(groupe["client"], groupe["score"], strict=True):
            if n >= par_jour:
                break
            vu = dernier.get(client)
            if vu is not None and (jour - vu).days < silence_jours:
                continue
            dernier[client] = jour
            retenues.append((client, jour, s))
            n += 1
    return pd.DataFrame(retenues, columns=["client", "jour", "score"])


def evaluer(a: pd.DataFrame, fraude: pd.DataFrame, duree: int = 3) -> dict[str, float]:
    """Précision : part des alertes qui tombent sur une fraude en cours.
    Rappel : part des fraudes signalées dans les `duree` jours suivant leur début."""
    f = fraude.assign(debut=pd.to_datetime(fraude["debut"]))
    trouvees, bonnes = set(), 0
    for c, j in zip(a["client"], a["jour"], strict=True):
        fin = f["debut"] + pd.Timedelta(days=duree)
        cas = f[(f["client"] == c) & (f["debut"] <= j) & (j <= fin)]
        if len(cas):
            bonnes += 1
            trouvees.update(cas.index)
    return {"alertes": len(a), "precision": round(bonnes / len(a), 3) if len(a) else 0.0,
            "rappel": round(len(trouvees) / len(f), 3) if len(f) else 0.0}


def raisons(t: pd.DataFrame, index: object, nb: int = 3) -> list[tuple[str, float, float]]:
    """Pour l'analyste : les variables où ce compte, ce jour-là, sort le plus de l'ordinaire.
    Renvoie (variable, valeur, part des comptes-jours qui font moins)."""
    ligne = t.loc[index]
    rangs = []
    for v in VARIABLES:
        if v == "anciennete":
            continue
        part = float((t[v] < ligne[v]).mean())
        rangs.append((v, float(ligne[v]), round(part, 4)))
    return sorted(rangs, key=lambda r: -r[2])[:nb]
