"""Alimentation de l'entrepôt d'analyse à partir des événements du grand livre.

L'entrepôt ne lit jamais les tables des domaines : il ne connaît que les événements.
Il ne garde ni nom ni numéro : chaque compte y est remplacé par une empreinte."""
import hashlib
import hmac
from collections.abc import Callable

import psycopg
from psycopg_pool import ConnectionPool

from mbokk.evenements import Consommateur, Evenement

TYPES = {"depot", "retrait", "envoi", "cotisation", "versement", "reception", "reserve",
         "confirme", "annule", "carte-blocage", "carte-compensation", "carte-annulation",
         "carte-expiration", "carte-remboursement"}


def pseudonyme(compte: str, cle: bytes) -> str:
    """Toujours la même empreinte pour le même compte, impossible à inverser sans la clé."""
    return hmac.new(cle, compte.encode(), hashlib.sha256).hexdigest()[:16]


def type_operation(cle_idempotence: str) -> str:
    """Le type se lit dans le préfixe de la clé : « envoi:D-… », « depot:… »."""
    prefixe = cle_idempotence.split(":", 1)[0]
    return prefixe if prefixe in TYPES else "autre"


def alimentation(cle_pseudo: bytes) -> Callable[[psycopg.Connection, Evenement], None]:
    def traiter(cx: psycopg.Connection, ev: Evenement) -> None:
        d = ev.donnees
        moment = cx.execute("SELECT cree_le FROM evenements WHERE id = %s",
                            (ev.id,)).fetchone()[0]  # type: ignore[index]
        for ligne in d["lignes"]:
            nature, devise = cx.execute("SELECT client, devise FROM comptes WHERE code = %s",
                                        (ligne["compte"],)).fetchone()  # type: ignore[misc]
            cx.execute(
                "INSERT INTO entrepot.operations(ecriture, jour, heure, type, compte_pseudo, "
                "nature_compte, devise, montant) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT DO NOTHING",
                (d["ecriture"], moment.date(), moment.hour, type_operation(d["cle"]),
                 pseudonyme(ligne["compte"], cle_pseudo),
                 "portefeuille" if nature else "interne", devise,
                 ligne["credit"] - ligne["debit"]))
    return traiter


def consommateur_entrepot(reserve: ConnectionPool, cle_pseudo: bytes) -> Consommateur:
    return Consommateur(reserve, "entrepot", alimentation(cle_pseudo), {"ecriture.passee"})
