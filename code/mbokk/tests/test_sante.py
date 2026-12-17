from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.reglages import Reglages


def test_sante(reserve: ConnectionPool) -> None:
    app = creer_app(Reglages(url_base="inutile", auth_simplifiee=True), reserve=reserve)
    with TestClient(app) as client:
        r = client.get("/sante")
    assert r.status_code == 200
    assert r.json() == {"etat": "ok", "zone": "SN"}
