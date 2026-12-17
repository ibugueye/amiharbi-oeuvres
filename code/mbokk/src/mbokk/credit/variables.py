"""Les variables du score, calculées à la date de la demande, sans regarder l'avenir.

Règle d'or : pour un prêt demandé le jour J, on n'utilise que ce qui était connu
AVANT le jour J. Une cotisation due avant J mais payée après J était, le jour J,
une cotisation impayée : c'est ainsi qu'il faut la compter."""
from datetime import timedelta

import numpy as np
import pandas as pd

FENETRE = 90                      # jours d'historique regardés
VARIABLES = ["anciennete", "jours_rentree", "rentrees_par_jour", "irregularite",
             "envois", "contacts", "part_retiree", "tontine_part_retard",
             "tontine_retard_max", "ratio_pret_rentrees"]


def _une_demande(ops_c: pd.DataFrame, cot_c: pd.DataFrame, inscription: pd.Timestamp,
                 jour: pd.Timestamp, montant: float) -> dict[str, float]:
    debut = jour - timedelta(days=FENETRE)
    o = ops_c[(ops_c["jour"] >= debut) & (ops_c["jour"] < jour)]
    rentrees = o[o["type"].isin(["depot", "reception"])]
    jours_actifs = min(FENETRE, max(1, (jour - max(debut, inscription)).days))
    total = float(rentrees["montant"].sum())
    par_jour = total / jours_actifs
    semaines = rentrees.groupby((rentrees["jour"] - debut).dt.days // 7)["montant"].sum()
    semaines = semaines.reindex(range(max(1, jours_actifs // 7)), fill_value=0)
    irregularite = float(semaines.std(ddof=0) / semaines.mean()) if semaines.mean() > 0 else np.nan
    envois = o[o["type"] == "envoi"]
    retraits = float(o.loc[o["type"] == "retrait", "montant"].sum())
    c = cot_c[cot_c["echeance"] < jour]
    if len(c):
        # Retard vu le jour J : on ne sait pas encore quand l'impayé sera réglé.
        retard = np.minimum(c["retard_jours"], (jour - c["echeance"]).dt.days)
        part_retard, retard_max = float((retard > 0).mean()), float(retard.max())
    else:
        part_retard, retard_max = np.nan, np.nan        # pas de tontine : on le dit
    return {
        "anciennete": float((jour - inscription).days),
        "jours_rentree": float(rentrees["jour"].nunique()),
        "rentrees_par_jour": par_jour,
        "irregularite": irregularite,
        "envois": float(len(envois)),
        "contacts": float(envois["contrepartie"].nunique()),
        "part_retiree": retraits / total if total > 0 else np.nan,
        "tontine_part_retard": part_retard,
        "tontine_retard_max": retard_max,
        "ratio_pret_rentrees": montant / par_jour if par_jour > 0 else np.nan,
    }


def variables_credit(clients: pd.DataFrame, operations: pd.DataFrame,
                     cotisations: pd.DataFrame, demandes: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par demande (colonnes client, jour, montant), avec les variables du score."""
    ops = operations.assign(jour=pd.to_datetime(operations["jour"]))
    cot = cotisations.assign(echeance=pd.to_datetime(cotisations["echeance"]))
    inscr = pd.to_datetime(clients.set_index("client")["inscription"])
    par_client = dict(tuple(ops.groupby("client")))
    cot_client = dict(tuple(cot.groupby("client")))
    vide_o, vide_c = ops.iloc[:0], cot.iloc[:0]
    lignes = []
    for d in demandes.itertuples(index=False):
        jour = pd.Timestamp(d.jour)
        lignes.append(_une_demande(par_client.get(d.client, vide_o),
                                   cot_client.get(d.client, vide_c),
                                   inscr[d.client], jour, float(d.montant)))
    return pd.concat([demandes.reset_index(drop=True), pd.DataFrame(lignes)], axis=1)
