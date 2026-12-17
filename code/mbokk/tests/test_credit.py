"""Le score de crédit : la grille, le service, et la cohérence entraînement / production."""
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.credit.api import Credit, Grille, Politique
from mbokk.grand_livre.api import GrandLivre
from mbokk.portefeuilles.api import OperationRefusee
from mbokk.reglages import Reglages

GRILLE: dict[str, Any] = {"version": "essai-1", "base": 0, "variables": [
    {"nom": "jours_rentree", "bornes": [10, 30], "points": [150, 200, 250], "manquant": 140},
    {"nom": "tontine_part_retard", "bornes": [0.0, 0.2], "points": [370, 340, 290],
     "manquant": 330},
]}


def test_grille_additionne_et_explique() -> None:
    g = Grille(GRILLE)
    bon = g.noter({"jours_rentree": 45, "tontine_part_retard": 0.0})
    assert bon.score == 620 and bon.raisons == []
    moyen = g.noter({"jours_rentree": 8, "tontine_part_retard": None})
    assert moyen.score == 150 + 330
    assert moyen.raisons == ["nombre de jours avec une rentrée d'argent",
                             "retards de cotisation à la tontine"]
    assert g.bornes_du_score() == (140 + 290, 250 + 370)


def test_grille_mal_formee_refusee() -> None:
    with pytest.raises(ValueError):
        Grille({"version": "x", "variables": [{"nom": "a", "bornes": [1], "points": [1],
                                              "manquant": 0}]})


def test_bornes_incluses_dans_la_classe_basse() -> None:
    g = Grille(GRILLE)
    assert g.noter({"jours_rentree": 10, "tontine_part_retard": 0.0}).points["jours_rentree"] == 150
    assert g.noter({"jours_rentree": 10.5, "tontine_part_retard": 0}).points["jours_rentree"] == 200


@pytest.fixture
def credit(livre: GrandLivre, reserve: ConnectionPool) -> tuple[Credit, list[str]]:
    from mbokk.portefeuilles.api import Portefeuilles
    pf = Portefeuilles(reserve, livre, b"secret")
    ids = [pf.ouvrir(f"77000000{i}", f"Cliente {i}").id for i in range(3)]
    valeurs = {ids[0]: {"jours_rentree": 45.0, "tontine_part_retard": 0.0},
               ids[1]: {"jours_rentree": 8.0, "tontine_part_retard": float("nan")},
               ids[2]: {"jours_rentree": 20.0, "tontine_part_retard": 0.1}}
    c = Credit(reserve, lambda client, jour, montant: dict(valeurs[client]),
               Politique(seuil_acceptation=590, seuil_revue=520,
                         paliers=((620, 100_000), (590, 50_000)), premier_pret_max=25_000))
    return c, ids


def test_sans_grille_pas_de_credit(credit: tuple[Credit, list[str]]) -> None:
    c, ids = credit
    with pytest.raises(OperationRefusee) as e:
        c.demander(ids[0], 10_000, date(2027, 7, 1))
    assert e.value.code == "credit_indisponible"


def test_decisions_et_premier_pret(credit: tuple[Credit, list[str]],
                                   reserve: ConnectionPool) -> None:
    c, ids = credit
    c.installer_grille(GRILLE, validee_par="Comité de crédit du 28/06/2027")
    c.activer("essai-1")
    jour = date(2027, 7, 1)
    d = c.demander(ids[0], 50_000, jour)           # bon score, mais premier prêt plafonné
    assert (d.decision, d.plafond) == ("revue", 25_000)
    d = c.demander(ids[0], 20_000, jour)
    assert (d.decision, d.plafond) == ("acceptee", 25_000)
    d = c.demander(ids[0], 80_000, jour + timedelta(days=40))
    assert (d.decision, d.plafond) == ("acceptee", 100_000)   # le plafond monte ensuite
    d = c.demander(ids[1], 10_000, jour)                     # 480 points : refus
    assert d.decision == "refusee" and d.plafond == 0 and len(d.raisons) == 2
    assert c.demander(ids[2], 10_000, jour).decision == "revue"   # 540 points
    with reserve.connection() as cx:
        n = cx.execute("SELECT count(*) FROM evenements "
                       "WHERE type = 'credit.demande_notee'").fetchone()
        v = cx.execute("SELECT variables FROM demandes_credit WHERE client = %s",
                       (ids[1],)).fetchone()
    assert n is not None and n[0] == 5
    assert v is not None and v[0]["tontine_part_retard"] is None   # NaN gardé comme absent


def test_une_seule_grille_active(credit: tuple[Credit, list[str]]) -> None:
    c, _ = credit
    c.installer_grille(GRILLE, "comité")
    c.installer_grille({**GRILLE, "version": "essai-2"}, "comité")
    c.activer("essai-1")
    c.activer("essai-2")
    with pytest.raises(ValueError):
        c.activer("inconnue")


def test_route_de_demande(reserve: ConnectionPool) -> None:
    gl = GrandLivre(reserve)
    gl.ouvrir_compte("CANT-XOF", "Banque de cantonnement", "XOF", "actif")
    gl.ouvrir_compte("FRAIS-XOF", "Frais encaissés", "XOF", "produit")
    with TestClient(creer_app(Reglages(url_base="inutile", auth_simplifiee=True),
                              reserve=reserve)) as http:
        st = http.app.state  # type: ignore[attr-defined]
        cid = st.portefeuilles.ouvrir("770000009", "Yacine Sarr").id
        assert http.post("/v1/credit/demandes", json={"montant": 10_000},
                         headers={"X-Client": cid}).status_code == 503
        st.credit.installer_grille(GRILLE, "comité")
        st.credit.activer("essai-1")
        r = http.post("/v1/credit/demandes", json={"montant": 10_000},
                      headers={"X-Client": cid})
        # Nouvelle cliente sans historique : peu de jours de rentrée, pas de tontine.
        assert r.status_code == 201 and r.json()["decision"] == "refusee"
        assert "score" not in r.json() and r.json()["raisons"]
        assert len(http.get("/v1/credit/demandes", headers={"X-Client": cid}).json()) == 1


def test_meme_variables_a_l_entrainement_et_en_production(livre: GrandLivre,
                                                          reserve: ConnectionPool) -> None:
    """Deux codes calculent les variables : ils doivent donner les mêmes valeurs."""
    import math

    import pandas as pd

    from mbokk.credit.variables import VARIABLES, variables_credit
    from mbokk.donnees.api import SourceEntrepot, consommateur_entrepot
    from mbokk.grand_livre.api import Ligne

    mouvements = [("depot:1", "CANT-XOF", "W-AWA", 30_000),
                  ("depot:2", "CANT-XOF", "W-AWA", 12_500),
                  ("envoi:1", "W-AWA", "W-MODOU", 5_000), ("envoi:2", "W-AWA", "W-MODOU", 2_500),
                  ("retrait:1", "W-AWA", "W-AGENT-CASTORS", 10_000)]
    for cle, de, vers, m in mouvements:
        livre.passer(cle, cle, [Ligne(de, debit=m), Ligne(vers, credit=m)])
    consommateur_entrepot(reserve, b"cle").tourner()
    aujourd_hui = date.today()
    jour = aujourd_hui + timedelta(days=1)
    prod = SourceEntrepot(reserve, b"cle", lambda c: "W-AWA")("AWA", jour, 20_000)

    ops = pd.DataFrame([
        {"jour": aujourd_hui, "type": cle.split(":")[0], "client": "AWA", "montant": m,
         "contrepartie": "MODOU" if cle.startswith("envoi") else ""}
        for cle, _, _, m in mouvements])
    clients = pd.DataFrame({"client": ["AWA"], "inscription": [aujourd_hui]})
    cotisations = pd.DataFrame(columns=["client", "echeance", "retard_jours"])
    entr = variables_credit(clients, ops, cotisations,
                            pd.DataFrame({"client": ["AWA"], "jour": [jour], "montant": [20_000]}))
    for nom in VARIABLES:
        a, b = prod[nom], entr.loc[0, nom]
        if a is None:
            assert math.isnan(b), nom
        else:
            assert a == pytest.approx(b), nom
