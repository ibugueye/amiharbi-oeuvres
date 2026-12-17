from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.reglages import Reglages


@pytest.fixture
def client(reserve: ConnectionPool) -> Iterator[TestClient]:
    livre = GrandLivre(reserve)
    livre.ouvrir_compte("CANT-XOF", "Banque de cantonnement", "XOF", "actif")
    livre.ouvrir_compte("FRAIS-XOF", "Frais encaissés", "XOF", "produit")
    reglages = Reglages(url_base="inutile", auth_simplifiee=True)
    with TestClient(creer_app(reglages, reserve=reserve)) as c:
        yield c


def test_parcours_complet(client: TestClient) -> None:
    pf = client.app.state.portefeuilles  # type: ignore[attr-defined]
    agent = pf.ouvrir("770000001", "Boutique Castors", agent=True)
    pf.livre.passer("float", "Achat de float", [Ligne("CANT-XOF", debit=1_000_000),
                                                Ligne(agent.compte, credit=1_000_000)])
    awa = client.post("/v1/clients", json={"telephone": "77 111 11 11", "nom": "Awa Ndiaye"})
    modou = client.post("/v1/clients", json={"telephone": "772222222", "nom": "Modou Diop"})
    assert awa.status_code == modou.status_code == 201
    a, m = awa.json()["id"], modou.json()["id"]

    r = client.post("/v1/agents/depots", headers={"X-Client": agent.id,
                    "Idempotency-Key": "depot-0001"},
                    json={"telephone": "771111111", "montant": 25_000})
    assert r.status_code == 201

    d = client.post("/v1/envois/devis", headers={"X-Client": a},
                    json={"telephone": "772222222", "montant": 10_000}).json()
    assert (d["beneficiaire"], d["frais"]) == ("Modou D.", 0)
    assert client.post("/v1/envois", headers={"X-Client": a},
                       json={"jeton": d["jeton"]}).status_code == 201
    assert client.get("/v1/moi", headers={"X-Client": m}).json()["solde"] == 10_000

    r = client.post("/v1/agents/retraits", headers={"X-Client": agent.id},
                    json={"telephone": "772222222", "montant": 4_000})
    demande = r.json()["demande"]
    r = client.post(f"/v1/retraits/{demande}/confirmation", headers={"X-Client": m})
    assert r.status_code == 201
    assert client.get("/v1/moi", headers={"X-Client": m}).json()["solde"] == 6_000


def test_refus_avec_code(client: TestClient) -> None:
    a = client.post("/v1/clients", json={"telephone": "771111111", "nom": "Awa"}).json()["id"]
    client.post("/v1/clients", json={"telephone": "772222222", "nom": "Modou Diop"})
    r = client.post("/v1/envois/devis", headers={"X-Client": a},
                    json={"telephone": "773333333", "montant": 1_000})
    assert r.status_code == 404 and r.json()["detail"]["code"] == "destinataire_inconnu"
    r = client.post("/v1/envois/devis", headers={"X-Client": a},
                    json={"telephone": "772222222", "montant": 500_000})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "plafond_operation"
