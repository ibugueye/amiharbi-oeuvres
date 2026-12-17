"""La démonstration locale : absente par défaut, complète et rejouable quand on l'active."""
import base64
import json
import re
import secrets
import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from psycopg_pool import ConnectionPool

from mbokk.acces.api import signer
from mbokk.app import creer_app
from mbokk.reglages import Reglages


def _app(reserve: ConnectionPool, demo: bool) -> TestClient:
    return TestClient(creer_app(Reglages(url_base="inutile", demo=demo), reserve=reserve))


@pytest.fixture
def demo(reserve: ConnectionPool) -> Iterator[TestClient]:
    with _app(reserve, True) as c:
        yield c


def test_absente_par_defaut(reserve: ConnectionPool) -> None:
    with _app(reserve, False) as c:
        assert c.get("/demo").status_code == 404
        assert c.post("/demo/preparer").status_code == 404


def test_preparer_deux_fois_sans_doublon(demo: TestClient) -> None:
    a = demo.post("/demo/preparer").json()
    b = demo.post("/demo/preparer").json()
    assert a == b and len(a["noms"]) == 6
    soldes = {s["nom"]: s["solde"] for s in demo.get("/demo/coulisses").json()["soldes"]}
    assert soldes["Portefeuille de Ndèye"] == 85_000
    assert soldes["Séquestre du cercle"] == 20_000          # Awa et Khady ont cotisé
    assert "Démonstration Mbokk" in demo.get("/demo").text


def test_parcours_signe_comme_la_page(demo: TestClient) -> None:
    info = demo.post("/demo/preparer").json()
    demo.post("/v1/acces/code-sms", json={"telephone": info["ndeye"]})
    code = re.search(r"\d{6}", demo.get(f"/demo/sms/{info['ndeye']}").json()["texte"])
    assert code
    r = demo.post("/v1/acces/appareils", json={"telephone": info["ndeye"], "code": code[0],
                                               "nom": "test"}).json()
    aid, cle = r["appareil"], base64.b64decode(r["cle"])

    def appel(methode: str, chemin: str, corps: object = None, pin: bool = False) -> Response:
        donnees = json.dumps(corps).encode() if corps is not None else b""
        h, nonce = int(time.time()), secrets.token_hex(12)
        entetes = {"X-Appareil": aid, "X-Horodatage": str(h), "X-Nonce": nonce,
                   "X-Signature": signer(cle, methode, chemin, h, nonce, donnees),
                   "Content-Type": "application/json"}
        if pin:
            entetes["X-Code-Secret"] = "2468"
        return demo.request(methode, chemin, content=donnees, headers=entetes)

    assert appel("PUT", "/v1/acces/code-secret", {"code": "2468"}).status_code == 204
    demo.post("/demo/rail/muet_refus")
    d = appel("POST", "/v1/paiements/devis", {"rail": "PISPI", "beneficiaire": info["moussa"],
                                              "nom": "Moussa Ba", "montant": 20_000}).json()
    e = appel("POST", "/v1/paiements", {"jeton": d["jeton"]}, pin=True)
    assert e.json()["etat"] == "envoye"                  
    pid = json.loads(base64.urlsafe_b64decode(d["jeton"].split(".")[0] + "=="))["id"]
    assert demo.post(f"/demo/relancer/{pid}").json()["etat"] == "annule"
    soldes = {s["nom"]: s["solde"] for s in demo.get("/demo/coulisses").json()["soldes"]}
    assert soldes["Portefeuille de Ndèye"] == 85_000       # remboursée, frais compris
    assert demo.post("/demo/autres-cotisent").json()["cotisantes"]
    assert demo.post("/demo/rail/inconnu").status_code == 422
