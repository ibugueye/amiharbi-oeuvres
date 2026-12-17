from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.canaux.api import LONGUEUR_MAX, TEXTES
from mbokk.grand_livre.api import Ligne
from mbokk.reglages import Reglages

AWA, MODOU = "+221771111111", "+221772222222"


@pytest.fixture
def http(reserve: ConnectionPool) -> Iterator[TestClient]:
    with TestClient(creer_app(Reglages(url_base="inutile"), reserve=reserve)) as c:
        app = c.app
        for tel, nom, solde in [(AWA, "Awa Ndiaye", 50_000), (MODOU, "Modou Diop", 0)]:
            cid = c.post("/v1/clients", json={"telephone": tel, "nom": nom}).json()["id"]
            compte = app.state.portefeuilles.client(cid).compte  # type: ignore[attr-defined]
            if solde:
                app.state.grand_livre.passer(f"i-{cid}", "Appro", [  # type: ignore[attr-defined]
                    Ligne("CANT-XOF", debit=solde), Ligne(compte, credit=solde)])
            app.state.acces.definir_code(cid, "2468")  # type: ignore[attr-defined]
        yield c


def ussd(http: TestClient, texte: str, session: str = "s-1", tel: str = AWA) -> str:
    r = http.post("/interne/ussd", data={"sessionId": session, "phoneNumber": tel, "text": texte})
    return r.text


def test_textes_tiennent_dans_un_ecran() -> None:
    for langue in TEXTES.values():
        for texte in langue.values():
            assert len("CON " + texte.format(solde="4 000 000", montant="2 000 000",
                                             nom="Modou D.", frais="16 000", liste="",
                                             tour=12, agent="Boutique Castors")) <= LONGUEUR_MAX


def test_solde(http: TestClient) -> None:
    assert ussd(http, "").startswith("CON Mbokk\n1. Solde")
    assert ussd(http, "1") == "CON Code secret :"
    assert ussd(http, "1*2468") == "END Votre solde : 50 000 F"


def test_envoi_et_saisie_renvoyee_par_la_passerelle(http: TestClient) -> None:
    ecran = ussd(http, "2*772222222*5000")
    assert "Modou D." in ecran and ecran.startswith("CON")
    assert ussd(http, "2*772222222*5000*2468") == "END Envoi effectué. Merci."
    # La passerelle renvoie la même saisie (délai dépassé chez l'opérateur) : rien de plus.
    assert ussd(http, "2*772222222*5000*2468") == "END Envoi effectué. Merci."
    assert ussd(http, "1*2468", session="s-2", tel=MODOU) == "END Votre solde : 5 000 F"
    assert ussd(http, "1*2468", session="s-3") == "END Votre solde : 45 000 F"


def test_code_faux(http: TestClient) -> None:
    assert ussd(http, "1*0000").startswith("END Code incorrect")


def test_numero_inconnu(http: TestClient) -> None:
    assert "Pas de compte Mbokk" in ussd(http, "", tel="+221779999999")


def test_tontine_par_ussd(http: TestClient) -> None:
    app = http.app
    tn, pf = app.state.tontines, app.state.portefeuilles  # type: ignore[attr-defined]
    awa, modou = pf.par_telephone(AWA), pf.par_telephone(MODOU)
    cid = tn.creer(awa.id, "Vendeuses de Castors", 1_000, 7, 2)
    tn.ajouter(cid, awa.id, MODOU)
    tn.demarrer(cid, awa.id, date(2027, 1, 4), graine="g")
    assert "1. Vendeuses de Castors" in ussd(http, "3")
    assert ussd(http, "3*1*2468") == "END Cotisation payée (tour 1)."
    assert ussd(http, "3*1*2468") == "END Cotisation payée (tour 1)."    # rejouée : rien de plus
    assert tn.tableau(cid, modou.id)[0]["payes"] == [awa.id]


def test_retrait_confirme_par_ussd(http: TestClient) -> None:
    app = http.app
    pf = app.state.portefeuilles  # type: ignore[attr-defined]
    agent = pf.ouvrir("770000001", "Boutique Castors", agent=True)
    app.state.grand_livre.passer("float", "Float", [  # type: ignore[attr-defined]
        Ligne("CANT-XOF", debit=100_000), Ligne(agent.compte, credit=100_000)])
    pf.demander_retrait(agent.id, AWA, 20_000)
    assert "20 000 F chez Boutique Castors" in ussd(http, "4")
    assert ussd(http, "4*2468").startswith("END Retrait confirmé")
    assert pf.journee_agent(agent.id)["especes_remises"] == 20_000


def test_langue_wolof(http: TestClient) -> None:
    assert ussd(http, "5*2") == "END Làkk bi des na."
    assert ussd(http, "", session="s-2").startswith("CON Mbokk\n1. Xool sa xaalis")
