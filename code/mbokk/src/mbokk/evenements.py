"""Événements : écrits avec les données, lus par les consommateurs à leur rythme (chapitre 15).

Ce module n'est pas un domaine : c'est une infrastructure commune, comme base.py."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool


@dataclass(frozen=True)
class Evenement:
    id: int
    type: str
    agregat: str
    donnees: dict[str, Any]


def emettre(cx: psycopg.Connection, type_: str, agregat: str, donnees: dict[str, Any]) -> None:
    """À appeler DANS la transaction qui modifie les données : tout ou rien."""
    cx.execute("INSERT INTO evenements(type, agregat, donnees) VALUES (%s, %s, %s)",
               (type_, agregat, Jsonb(json.loads(json.dumps(donnees, default=str)))))


Traitement = Callable[[psycopg.Connection, Evenement], None]


class Consommateur:
    """Lit les événements dans l'ordre des transactions qui les ont écrits.

    Le piège : les identifiants ne sont pas attribués dans l'ordre des validations.
    Une transaction longue peut valider l'événement 10 après que l'événement 11 est
    visible. On ne lit donc que les événements des transactions plus anciennes que la
    plus ancienne transaction encore en cours : celles-là sont toutes terminées."""

    def __init__(self, reserve: ConnectionPool, nom: str, traiter: Traitement,
                 types: set[str] | None = None):
        self.reserve, self.nom, self.traiter, self.types = reserve, nom, traiter, types

    def tourner(self, limite: int = 500) -> int:
        with self.reserve.connection() as cx, cx.transaction():
            cx.execute("INSERT INTO curseurs(consommateur) VALUES (%s) ON CONFLICT DO NOTHING",
                       (self.nom,))
            xid, eid = cx.execute("SELECT dernier_xid, dernier_id FROM curseurs "
                                  "WHERE consommateur = %s FOR UPDATE",
                                  (self.nom,)).fetchone()  # type: ignore[misc]
            lignes = cx.execute(
                "SELECT id, type, agregat, donnees, xid FROM evenements "
                "WHERE (xid, id) > (%s::xid8, %s) "
                "AND xid < pg_snapshot_xmin(pg_current_snapshot()) "
                "ORDER BY xid, id LIMIT %s", (xid, eid, limite)).fetchall()
            for i, type_, agregat, donnees, x in lignes:
                if self.types is None or type_ in self.types:
                    self.traiter(cx, Evenement(i, type_, agregat, donnees))
                xid, eid = x, i
            cx.execute("UPDATE curseurs SET dernier_xid = %s, dernier_id = %s "
                       "WHERE consommateur = %s", (xid, eid, self.nom))
        return len(lignes)
