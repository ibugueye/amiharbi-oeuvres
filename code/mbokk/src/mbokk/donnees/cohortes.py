"""Cohortes et rétention (chapitre 23).

Une cohorte regroupe les clientes arrivées le même mois. On suit, mois après mois, la
part de chaque cohorte encore active. C'est la mesure qui distingue une croissance
saine (les cohortes restent) d'une croissance qui fuit (on remplace sans cesse)."""
import numpy as np
import pandas as pd


def retention(operations: pd.DataFrame, colonne_client: str = "client") -> pd.DataFrame:
    """Lignes : mois d'arrivée. Colonnes : mois écoulés depuis l'arrivée (0, 1, 2…).
    Valeurs : part des clientes de la cohorte qui ont initié au moins une opération ce
    mois-là. Les âges que la cohorte n'a pas encore vécus sont vides, pas nuls."""
    o = operations.assign(mois=pd.to_datetime(operations["jour"]).dt.to_period("M"))
    premier = o.groupby(colonne_client)["mois"].min().rename("cohorte")
    o = o.join(premier, on=colonne_client)
    o["age"] = (o["mois"] - o["cohorte"]).apply(lambda d: d.n)
    actives = o.groupby(["cohorte", "age"])[colonne_client].nunique().unstack(fill_value=0)
    table = actives.div(actives[0], axis=0)
    dernier = o["mois"].max()
    for c in table.index:
        table.loc[c, [a for a in table.columns if a > (dernier - c).n]] = np.nan
    return table.round(3)


def courbe(table: pd.DataFrame, min_cohortes: int = 2) -> pd.Series:
    """Rétention moyenne par âge, sur les âges vécus par au moins `min_cohortes` cohortes."""
    n = table.notna().sum()
    return table.mean()[n >= min_cohortes].round(3).rename("retention")
