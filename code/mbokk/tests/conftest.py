"""Chaque test part d'une base vide, migrée à neuf : aucun test ne dépend d'un autre."""
import os
from collections.abc import Iterator

import psycopg
import pytest
from psycopg_pool import ConnectionPool

from mbokk.base import migrer, ouvrir_reserve
from mbokk.grand_livre.api import GrandLivre

URL = os.environ.get("MBOKK_BASE_TEST", "postgresql://mbokk@/mbokk_test?host=/tmp")


@pytest.fixture
def reserve() -> Iterator[ConnectionPool]:
    with psycopg.connect(URL, autocommit=True) as cx:
        cx.execute("DROP SCHEMA IF EXISTS entrepot CASCADE")
        cx.execute("DROP SCHEMA public CASCADE")
        cx.execute("CREATE SCHEMA public")
        migrer(cx)
    r = ouvrir_reserve(URL, taille=20)
    yield r
    r.close()


@pytest.fixture
def livre(reserve: ConnectionPool) -> GrandLivre:
    """Le plan de comptes minimal de la cellule Sénégal, un agent et deux clients."""
    gl = GrandLivre(reserve)
    gl.ouvrir_compte("CANT-XOF", "Banque de cantonnement", "XOF", "actif")
    gl.ouvrir_compte("W-AGENT-CASTORS", "Agent du marché Castors", "XOF", "passif", client=True)
    gl.ouvrir_compte("FRAIS-XOF", "Frais encaissés", "XOF", "produit")
    gl.ouvrir_compte("W-AWA", "Portefeuille d'Awa", "XOF", "passif", client=True)
    gl.ouvrir_compte("W-MODOU", "Portefeuille de Modou", "XOF", "passif", client=True)
    return gl
