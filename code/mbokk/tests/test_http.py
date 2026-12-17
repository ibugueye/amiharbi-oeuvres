from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.grand_livre.api import GrandLivre
from mbokk.reglages import Reglages

URL = "/interne/grand-livre"


@pytest.fixture
def client(livre: GrandLivre, reserve: ConnectionPool) -> Iterator[TestClient]:
    reglages = Reglages(url_base="inutile", auth_simplifiee=True)
    with TestClient(creer_app(reglages, reserve=reserve)) as c:
        c.post(f"{URL}/ecritures", headers={"Idempotency-Key": "init-0001"}, json={
            "libelle": "Approvisionnement",
            "lignes": [{"compte": "CANT-XOF", "debit": 50_000},
                       {"compte": "W-AWA", "credit": 50_000}]})
        yield c


def envoi(montant: int) -> dict[str, object]:
    return {"libelle": "Envoi", "lignes": [{"compte": "W-AWA", "debit": montant},
                                          {"compte": "W-MODOU", "credit": montant}]}


def test_envoi_puis_rejeu(client: TestClient) -> None:
    h = {"Idempotency-Key": "envoi-0001"}
    r1 = client.post(f"{URL}/ecritures", headers=h, json=envoi(10_000))
    r2 = client.post(f"{URL}/ecritures", headers=h, json=envoi(10_000))
    assert (r1.status_code, r2.status_code) == (201, 200)
    assert r1.json()["ecriture"] == r2.json()["ecriture"]
    assert client.get(f"{URL}/comptes/W-AWA/solde").json()["solde"] == 40_000


def test_erreurs(client: TestClient) -> None:
    h = {"Idempotency-Key": "envoi-0002"}
    assert client.post(f"{URL}/ecritures", json=envoi(1)).status_code == 422    # pas de clé
    r = client.post(f"{URL}/ecritures", headers=h, json=envoi(90_000))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "solde_insuffisant"
    assert client.post(f"{URL}/ecritures", headers=h, json=envoi(5)).status_code == 201
    assert client.post(f"{URL}/ecritures", headers=h, json=envoi(6)).status_code == 409
    assert client.get(f"{URL}/comptes/W-X/solde").status_code == 404


def test_releve(client: TestClient) -> None:
    for i in range(3):
        client.post(f"{URL}/ecritures", headers={"Idempotency-Key": f"envoi-r{i:04}"},
                    json=envoi(1_000))
    page = client.get(f"{URL}/comptes/W-AWA/releve", params={"limite": 2}).json()
    assert [m["solde_apres"] for m in page["mouvements"]] == [47_000, 48_000]
    suite = client.get(f"{URL}/comptes/W-AWA/releve",
                       params={"limite": 2, "avant": page["avant"]}).json()
    assert [m["solde_apres"] for m in suite["mouvements"]] == [49_000, 50_000]
