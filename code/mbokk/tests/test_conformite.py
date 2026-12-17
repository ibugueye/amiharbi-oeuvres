"""Conformité au quotidien : calendrier des obligations et réclamations."""
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.backoffice.api import Backoffice
from mbokk.conformite.api import (
    OBLIGATIONS_SN,
    RECOURS,
    Obligation,
    Reclamations,
    a_venir,
    accomplir,
    en_retard,
    planifier,
    synchroniser,
)
from mbokk.conformite.calendrier import echeance
from mbokk.grand_livre.api import GrandLivre
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles
from mbokk.reglages import Reglages

MENSUELLE = Obligation("etats", "États", "texte", "mensuelle", 15, "conformite")
TRIMESTRE = Obligation("trim", "Trimestriel", "texte", "trimestrielle", 30, "conformite")
ANNUELLE = Obligation("an", "Annuel", "texte", "annuelle", 90, "conformite")


def test_echeances() -> None:
    assert echeance(date(2027, 1, 1), MENSUELLE) == date(2027, 2, 15)
    assert echeance(date(2027, 12, 1), MENSUELLE) == date(2028, 1, 15)
    assert echeance(date(2027, 4, 1), TRIMESTRE) == date(2027, 7, 30)
    assert echeance(date(2027, 1, 1), ANNUELLE) == date(2028, 3, 30)


def test_calendrier(reserve: ConnectionPool) -> None:
    with reserve.connection() as cx:
        synchroniser(cx, [MENSUELLE, TRIMESTRE])
        assert planifier(cx, [MENSUELLE, TRIMESTRE], date(2027, 1, 10), date(2027, 6, 30)) == 8
        assert planifier(cx, [MENSUELLE, TRIMESTRE], date(2027, 1, 10), date(2027, 6, 30)) == 0
        assert [o for o, *_ in a_venir(cx, date(2027, 2, 10))] == ["etats"]
        with pytest.raises(ValueError):
            accomplir(cx, "etats", date(2027, 1, 1), "mareme", " ")
        accomplir(cx, "etats", date(2027, 1, 1), "mareme", "GED/BCEAO/2027-01, empreinte 4f2a")
        retards = [(o, p) for o, p, *_ in en_retard(cx, date(2027, 5, 1))]
        assert retards == [("etats", date(2027, 2, 1)), ("etats", date(2027, 3, 1)),
                           ("trim", date(2027, 1, 1))]
        synchroniser(cx, [MENSUELLE])               # l'obligation trimestrielle disparaît
        assert ("trim", date(2027, 1, 1)) not in [(o, p) for o, p, *_ in
                                                  en_retard(cx, date(2027, 5, 1))]


def test_liste_de_la_cellule_senegal_complete() -> None:
    codes = [o.code for o in OBLIGATIONS_SN]
    assert len(codes) == len(set(codes))
    assert all(o.source and o.responsable for o in OBLIGATIONS_SN)
    assert {"etats_bceao", "stats_reclamations", "rapport_lbcft", "couverture"} <= set(codes)


class Horloge:
    def __init__(self) -> None:
        self.t = datetime(2027, 3, 1, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t


@pytest.fixture
def rec(reserve: ConnectionPool) -> tuple[Reclamations, str, Horloge]:
    livre = GrandLivre(reserve)
    livre.ouvrir_compte("CANT-XOF", "Banque", "XOF", "actif")
    livre.ouvrir_compte("FRAIS-XOF", "Frais", "XOF", "produit")
    pf = Portefeuilles(reserve, livre, b"s")
    awa = pf.ouvrir("771111111", "Awa Ndiaye").id
    bo = Backoffice(reserve, livre, pf)
    bo.creer_operateur("binta", "Binta Fall", "conseiller")
    bo.creer_operateur("mareme", "Marème Faye", "conformite")
    h = Horloge()
    return Reclamations(reserve, bo, horloge=h), awa, h


def test_parcours_d_une_reclamation(rec: tuple[Reclamations, str, Horloge]) -> None:
    r, awa, h = rec
    rid = r.enregistrer(awa, "telephone", "frais", "Frais prélevés deux fois le 28 février")
    h.t += timedelta(days=3)
    assert r.en_retard() == {"accuse": [rid], "reponse": []}
    r.accuser("binta", rid)
    with pytest.raises(OperationRefusee):
        r.accuser("mareme", rid)                      # la conformité ne traite pas
    h.t += timedelta(days=13)
    assert r.en_retard()["reponse"] == [rid]
    texte = r.repondre("binta", rid, "fondee", "Nous vous avons remboursé 125 F.")
    assert texte.endswith(RECOURS)
    with pytest.raises(OperationRefusee):
        r.repondre("binta", rid, "fondee", "encore")
    r.contester(awa, rid)
    s = r.statistiques("mareme", datetime(2027, 3, 1, tzinfo=UTC), datetime(2027, 4, 1, tzinfo=UTC))
    assert s["recues"] == 1 and s["part_fondees"] == 1.0
    assert s["hors_delai"] == 1 and s["contestees"] == 1 and s["delai_median_jours"] == 16.0


def test_categorie_inconnue_et_description_vide(rec: tuple[Reclamations, str, Horloge]) -> None:
    r, awa, _ = rec
    rid = r.enregistrer(awa, "ussd", "nimporte", "Mon agent était fermé")
    assert r.de(awa)[0]["categorie"] == "autre" and r.de(awa)[0]["reclamation"] == rid
    with pytest.raises(OperationRefusee):
        r.enregistrer(awa, "ussd", "frais", "   ")


def test_route_reclamation(reserve: ConnectionPool) -> None:
    gl = GrandLivre(reserve)
    gl.ouvrir_compte("CANT-XOF", "Banque", "XOF", "actif")
    gl.ouvrir_compte("FRAIS-XOF", "Frais", "XOF", "produit")
    with TestClient(creer_app(Reglages(url_base="inutile", auth_simplifiee=True),
                              reserve=reserve)) as http:
        c = http.app.state.portefeuilles.ouvrir("771111111", "Awa")  # type: ignore[attr-defined]
        r = http.post("/v1/reclamations", json={"categorie": "envoi",
                                               "description": "Envoi non reçu par ma mère"},
                      headers={"X-Client": c.id})
        assert r.status_code == 201 and r.json()["reponse"] is None
        assert len(http.get("/v1/reclamations", headers={"X-Client": c.id}).json()) == 1


def test_registre_des_ecarts(rec: tuple[Reclamations, str, Horloge],
                             reserve: ConnectionPool) -> None:
    from mbokk.conformite.api import Ecarts
    r, _, _ = rec
    r.bo.creer_operateur("coumba", "Coumba Sarr", "conformite")
    e = Ecarts(reserve, r.bo)
    with pytest.raises(OperationRefusee):
        e.constater("binta", "x", "interne", 2, "x", "x", "x", "x", date(2027, 3, 15))
    eid = e.constater("mareme", "Agents non formés", "interne", 1,
                      "38 agents activés sans formation", "Formation annuelle seulement",
                      "Former sous 15 jours ; activation conditionnée", "Réseau",
                      date(2027, 3, 1))
    assert e.ouverts(date(2027, 3, 2))[0]["en_retard"] is True
    with pytest.raises(OperationRefusee):
        e.clore("mareme", eid, "attestations")             # pas celle qui a constaté
    with pytest.raises(OperationRefusee):
        e.clore("coumba", eid, "  ")
    e.clore("coumba", eid, "GED/formation/2027-02, 38 attestations")
    assert e.ouverts(date(2027, 3, 2)) == []
