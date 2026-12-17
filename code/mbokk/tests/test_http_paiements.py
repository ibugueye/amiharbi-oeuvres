from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.grand_livre.api import Ligne
from mbokk.reglages import Reglages


@pytest.fixture
def client(reserve: ConnectionPool) -> Iterator[TestClient]:
    reglages = Reglages(url_base="inutile", auth_simplifiee=True)
    with TestClient(creer_app(reglages, reserve=reserve)) as c:
        yield c


def test_envoi_pispi_et_reception(client: TestClient) -> None:
    app = client.app
    rail = app.state.paiements.rails["PISPI"].rail  # type: ignore[attr-defined]
    rail.comptes["+221773333333"] = "Fatou Sow"
    a = client.post("/v1/clients", json={"telephone": "771111111", "nom": "Awa"}).json()["id"]
    awa = app.state.portefeuilles.client(a)  # type: ignore[attr-defined]
    app.state.grand_livre.passer("init", "Approvisionnement", [  # type: ignore[attr-defined]
        Ligne("CANT-XOF", debit=50_000), Ligne(awa.compte, credit=50_000)])

    d = client.post("/v1/paiements/devis", headers={"X-Client": a}, json={
        "rail": "PISPI", "beneficiaire": "+221773333333", "nom": "Fatou Sow",
        "montant": 20_000}).json()
    assert (d["frais"], d["correspondance"]) == (100, "oui")
    r = client.post("/v1/paiements", headers={"X-Client": a}, json={"jeton": d["jeton"]})
    assert (r.status_code, r.json()["etat"]) == (202, "confirme")

    corps, sig = rail.notification_entrante("R-9", "+221771111111", 5_000, "Orange Money")
    r = client.post("/interne/rails/PISPI/notifications", content=corps,
                    headers={"X-Signature": sig})
    assert r.json()["statut"] == "creditee"
    assert client.get("/v1/moi", headers={"X-Client": a}).json()["solde"] == 50_000 - 20_100 + 5_000
    r = client.post("/interne/rails/PISPI/notifications", content=corps,
                    headers={"X-Signature": "faux"})
    assert r.status_code == 401


def test_carte_par_http(client: TestClient) -> None:
    app = client.app
    a = client.post("/v1/clients", json={"telephone": "771111111", "nom": "Awa"}).json()["id"]
    pf = app.state.portefeuilles  # type: ignore[attr-defined]
    pf.changer(a, auteur="test", niveau=2)
    app.state.grand_livre.passer("init", "Appro", [  # type: ignore[attr-defined]
        Ligne("CANT-XOF", debit=50_000), Ligne(pf.client(a).compte, credit=50_000)])
    carte = client.post("/v1/cartes", headers={"X-Client": a}).json()
    assert set(carte) == {"id", "derniers_chiffres", "expire_fin", "plafond_jour"}
    proc = app.state.cartes.proc  # type: ignore[attr-defined]
    jeton = app.state.cartes.carte(carte["id"]).jeton  # type: ignore[attr-defined]
    m = proc.message_autorisation(jeton, 5_000, "Boulangerie")
    assert client.post("/interne/processeur/autorisations", json=m).json()["approuvee"]
    r = client.patch(f"/v1/cartes/{carte['id']}", headers={"X-Client": a},
                     json={"statut": "bloquee"})
    assert r.json()["statut"] == "bloquee"


def test_tontine_par_http(client: TestClient) -> None:
    app = client.app
    ids = []
    for i in range(3):
        r = client.post("/v1/clients", json={"telephone": f"77300000{i}", "nom": f"M{i}"})
        ids.append(r.json()["id"])
        compte = app.state.portefeuilles.client(ids[-1]).compte  # type: ignore[attr-defined]
        app.state.grand_livre.passer(f"i{i}", "Appro", [  # type: ignore[attr-defined]
            Ligne("CANT-XOF", debit=20_000), Ligne(compte, credit=20_000)])
    h = {"X-Client": ids[0]}
    cid = client.post("/v1/cercles", headers=h, json={
        "nom": "Cercle test", "cotisation": 5_000, "periodicite_jours": 7,
        "taille": 3}).json()["id"]
    for i in (1, 2):
        client.post(f"/v1/cercles/{cid}/membres", headers=h, json={"telephone": f"77300000{i}"})
    d = client.post(f"/v1/cercles/{cid}/demarrage", headers=h, json={"debut": "2027-01-04"})
    assert len(d.json()["ordre"]) == 3 and d.json()["graine"]
    for m in ids:
        r = client.post(f"/v1/cercles/{cid}/cotisations", headers={"X-Client": m})
        assert r.status_code == 201
    t = client.get(f"/v1/cercles/{cid}", headers={"X-Client": ids[1]}).json()
    assert t["tours"][0]["statut"] == "verse"
