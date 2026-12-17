"""Les données synthétiques doivent être reproductibles et plausibles."""
from datetime import timedelta
from pathlib import Path

import pandas as pd
import pytest

from mbokk.donnees.synthetiques import Parametres, generer


@pytest.fixture(scope="module")
def tables(tmp_path_factory: pytest.TempPathFactory) -> dict[str, pd.DataFrame]:
    return generer(Parametres(nb_clients=1_500, sortie=tmp_path_factory.mktemp("synth")))


def test_reproductible(tmp_path: Path, tables: dict[str, pd.DataFrame]) -> None:
    autre = generer(Parametres(nb_clients=1_500, sortie=tmp_path))
    assert autre["operations"].equals(tables["operations"])
    differente = generer(Parametres(nb_clients=1_500, graine=1, sortie=tmp_path))
    assert not differente["operations"].equals(tables["operations"])


def test_montants_ronds_et_positifs(tables: dict[str, pd.DataFrame]) -> None:
    ops = tables["operations"]
    assert (ops["montant"] > 0).all()
    assert (ops.loc[ops["type"] == "envoi", "montant"] % 500 == 0).mean() > 0.95


def test_pic_avant_la_tabaski(tables: dict[str, pd.DataFrame]) -> None:
    ops = tables["operations"]
    envois = ops[ops["type"] == "envoi"].groupby("jour")["montant"].sum()
    tabaski = Parametres().tabaski
    veille = envois[(envois.index >= tabaski - timedelta(days=10)) & (envois.index < tabaski)]
    assert veille.mean() > 1.8 * envois.mean()


def test_taux_de_defaut_proche_de_la_cible(tables: dict[str, pd.DataFrame]) -> None:
    assert 0.06 <= tables["prets"]["defaut"].mean() <= 0.10


def test_les_retards_de_tontine_annoncent_les_defauts(tables: dict[str, pd.DataFrame]) -> None:
    c, p = tables["cotisations"], tables["prets"]
    retards = c.groupby("client")["retard_jours"].apply(lambda x: (x > 0).mean())
    m = p.merge(retards.rename("part_retards"), left_on="client", right_index=True)
    ponctuels = m[m["part_retards"] <= m["part_retards"].median()]["defaut"].mean()
    retardataires = m[m["part_retards"] > m["part_retards"].median()]["defaut"].mean()
    assert retardataires > 2 * ponctuels


def test_comptes_de_passage_detectables(tables: dict[str, pd.DataFrame]) -> None:
    """Chaque compte de passage injecté a le profil du chapitre 6, sur ses 48 heures."""
    ops = tables["operations"]
    fraudes = tables["fraude"].query("scenario == 'compte_de_passage'")
    for client, debut in zip(fraudes["client"], fraudes["debut"], strict=True):
        fenetre = ops[(ops["jour"] >= debut) & (ops["jour"] <= debut + timedelta(days=2))]
        recus = fenetre[(fenetre["type"] == "envoi") & (fenetre["contrepartie"] == client)]
        sortis = fenetre[(fenetre["type"] == "envoi") & (fenetre["client"] == client)]
        assert recus["client"].nunique() >= 5
        assert sortis["montant"].sum() >= 0.7 * recus["montant"].sum()


def test_aucun_nom_ni_telephone(tables: dict[str, pd.DataFrame]) -> None:
    assert "nom" not in tables["clients"] and "telephone" not in tables["clients"]
