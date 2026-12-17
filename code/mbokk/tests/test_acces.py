import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.canaux.client import ClientMbokk
from mbokk.grand_livre.api import Ligne
from mbokk.reglages import Reglages


@pytest.fixture
def http(reserve: ConnectionPool) -> Iterator[TestClient]:
    with TestClient(creer_app(Reglages(url_base="inutile"), reserve=reserve)) as c:
        yield c


def preparer(http: TestClient, telephone: str, nom: str, solde: int = 0) -> str:
    """Inscription et approvisionnement, comme le ferait un agent."""
    cid = http.post("/v1/clients", json={"telephone": telephone, "nom": nom}).json()["id"]
    if solde:
        app = http.app
        compte = app.state.portefeuilles.client(cid).compte  # type: ignore[attr-defined]
        app.state.grand_livre.passer(f"init-{cid}", "Appro", [  # type: ignore[attr-defined]
            Ligne("CANT-XOF", debit=solde), Ligne(compte, credit=solde)])
    return cid


def code_recu(http: TestClient, telephone: str) -> str:
    sms = http.app.state.acces.sms_envoyes(telephone)  # type: ignore[attr-defined]
    return re.search(r"\d{6}", sms[-1]).group()  # type: ignore[union-attr]


def test_parcours_signe(http: TestClient) -> None:
    preparer(http, "771111111", "Awa Ndiaye", 50_000)
    preparer(http, "772222222", "Modou Diop")
    awa = ClientMbokk(http)
    awa.enregistrer("771111111", lambda: code_recu(http, "+221771111111"), "Tecno Spark")
    assert awa.appeler("PUT", "/v1/acces/code-secret", {"code": "2468"}).status_code == 204
    assert awa.appeler("GET", "/v1/moi").json()["solde"] == 50_000
    devis = awa.appeler("POST", "/v1/envois/devis",
                        {"telephone": "772222222", "montant": 5_000}).json()
    sans_code = awa.appeler("POST", "/v1/envois", {"jeton": devis["jeton"]})
    assert sans_code.status_code == 403
    r = awa.appeler("POST", "/v1/envois", {"jeton": devis["jeton"]}, code_secret="2468")
    assert r.status_code == 201
    assert awa.appeler("GET", "/v1/moi").json()["solde"] == 45_000


def test_sans_signature_ou_falsifiee(http: TestClient) -> None:
    preparer(http, "771111111", "Awa Ndiaye")
    assert http.get("/v1/moi").status_code == 401
    assert http.get("/v1/moi", headers={"X-Client": "C-QUELCONQUE"}).status_code == 401
    awa = ClientMbokk(http)
    awa.enregistrer("771111111", lambda: code_recu(http, "+221771111111"), "Itel")
    awa.cle = b"x" * 32                                       # une autre clé
    assert awa.appeler("GET", "/v1/moi").status_code == 401


def test_rejeu_refuse(http: TestClient) -> None:
    preparer(http, "771111111", "Awa Ndiaye")
    awa = ClientMbokk(http)
    awa.enregistrer("771111111", lambda: code_recu(http, "+221771111111"), "Itel")
    assert awa.appeler("GET", "/v1/moi", nonce="n-1").status_code == 200
    assert awa.appeler("GET", "/v1/moi", nonce="n-1").status_code == 401


def test_requete_trop_ancienne(http: TestClient) -> None:
    preparer(http, "771111111", "Awa Ndiaye")
    awa = ClientMbokk(http)
    awa.enregistrer("771111111", lambda: code_recu(http, "+221771111111"), "Itel")
    awa.horloge = lambda: datetime.now(UTC).timestamp() - 600
    assert awa.appeler("GET", "/v1/moi").status_code == 401


def test_code_sms_faux_puis_trop_de_demandes(http: TestClient) -> None:
    preparer(http, "771111111", "Awa Ndiaye")
    http.post("/v1/acces/code-sms", json={"telephone": "771111111"})
    r = http.post("/v1/acces/appareils", json={"telephone": "771111111", "code": "000000",
                                               "nom": "X"})
    assert r.status_code == 422
    for _ in range(2):
        assert http.post("/v1/acces/code-sms", json={"telephone": "771111111"}).status_code == 202
    assert http.post("/v1/acces/code-sms", json={"telephone": "771111111"}).status_code == 422
    # Un numéro inconnu reçoit la même réponse qu'un numéro client.
    assert http.post("/v1/acces/code-sms", json={"telephone": "779999999"}).status_code == 202


def test_code_secret_bloque_apres_trois_echecs(http: TestClient) -> None:
    preparer(http, "771111111", "Awa Ndiaye", 50_000)
    preparer(http, "772222222", "Modou Diop")
    awa = ClientMbokk(http)
    awa.enregistrer("771111111", lambda: code_recu(http, "+221771111111"), "Itel")
    awa.appeler("PUT", "/v1/acces/code-secret", {"code": "2468"})
    # Changer de code sans donner l'ancien compte comme un échec.
    assert awa.appeler("PUT", "/v1/acces/code-secret", {"code": "1234"}).status_code == 403
    devis = awa.appeler("POST", "/v1/envois/devis",
                        {"telephone": "772222222", "montant": 1_000}).json()
    codes = [awa.appeler("POST", "/v1/envois", {"jeton": devis["jeton"]},
                         code_secret="9999").json()["detail"]["code"] for _ in range(3)]
    assert codes == ["code_faux", "code_faux", "code_bloque"]
    r = awa.appeler("POST", "/v1/envois", {"jeton": devis["jeton"]}, code_secret="2468")
    assert r.json()["detail"]["code"] == "code_bloque"


def test_nouvel_appareil_en_quarantaine(http: TestClient) -> None:
    preparer(http, "771111111", "Awa Ndiaye", 50_000)
    preparer(http, "772222222", "Modou Diop")
    ancien = ClientMbokk(http)
    ancien.enregistrer("771111111", lambda: code_recu(http, "+221771111111"), "Itel")
    ancien.appeler("PUT", "/v1/acces/code-secret", {"code": "2468"})
    nouveau = ClientMbokk(http)
    nouveau.enregistrer("771111111", lambda: code_recu(http, "+221771111111"), "Inconnu")
    assert "nouvel appareil" in http.app.state.acces.sms_envoyes(  # type: ignore[attr-defined]
        "+221771111111")[-1]
    devis = nouveau.appeler("POST", "/v1/envois/devis",
                            {"telephone": "772222222", "montant": 1_000}).json()
    r = nouveau.appeler("POST", "/v1/envois", {"jeton": devis["jeton"]}, code_secret="2468")
    assert r.json()["detail"]["code"] == "appareil_en_quarantaine"
    assert nouveau.appeler("GET", "/v1/moi").status_code == 200   # consulter reste possible
    acces = http.app.state.acces  # type: ignore[attr-defined]
    acces.horloge = lambda: datetime.now(UTC) + timedelta(hours=73)
    nouveau.horloge = lambda: (datetime.now(UTC) + timedelta(hours=73)).timestamp()
    r = nouveau.appeler("POST", "/v1/envois", {"jeton": devis["jeton"]}, code_secret="2468")
    assert r.status_code == 201                                  # la quarantaine est levée
