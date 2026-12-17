"""Le dossier d'alerte : de l'ouverture à la décision (chapitres 6 et 17).

ouverte -> en_analyse -> classee
                      -> a_valider -> declaree   (validée par une SECONDE personne)
                                   -> en_analyse (renvoyée)

Chaque passage est une transition conditionnelle (chapitre 11) et laisse une étape
signée dans le dossier. Les décisions servent ensuite d'étiquettes aux modèles."""
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from mbokk.evenements import emettre
from mbokk.portefeuilles.api import OperationRefusee

DELAIS = {"haute": timedelta(hours=24), "normale": timedelta(days=5)}


class Alertes:
    def __init__(self, reserve: ConnectionPool,
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.horloge = reserve, horloge

    def ouvrir(self, client: str, source: str, score: float, contexte: dict[str, Any],
               gravite: str = "normale") -> int:
        """Ouvre une alerte, ou complète celle qui est déjà en cours pour ce client."""
        with self.reserve.connection() as cx, cx.transaction():
            ligne = cx.execute(
                "INSERT INTO alertes(client, source, score, contexte, echeance) "
                "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING id",
                (client, source, score, Jsonb(contexte),
                 self.horloge() + DELAIS[gravite])).fetchone()
            if ligne is None:
                en_cours = cx.execute("SELECT id FROM alertes WHERE client = %s AND etat IN "
                                      "('ouverte', 'en_analyse', 'a_valider')",
                                      (client,)).fetchone()
                assert en_cours is not None
                cx.execute("INSERT INTO etapes_alerte(alerte, etat, auteur, motif) "
                           "VALUES (%s, 'complement', %s, %s)",
                           (en_cours[0], source, f"nouveau signal, score {score:.3f}"))
                return int(en_cours[0])
            cx.execute("INSERT INTO etapes_alerte(alerte, etat, auteur, motif) "
                       "VALUES (%s, 'ouverte', %s, 'ouverture automatique')", (ligne[0], source))
            emettre(cx, "alerte.ouverte", "alerte", {"alerte": ligne[0], "source": source})
            return int(ligne[0])

    def _passer(self, alerte: int, de: tuple[str, ...], vers: str, auteur: str, motif: str,
                analyste: str | None = None) -> None:
        if not motif.strip():
            raise OperationRefusee("motif_obligatoire", "Chaque décision doit être motivée.")
        with self.reserve.connection() as cx, cx.transaction():
            r = cx.execute("UPDATE alertes SET etat = %s, analyste = coalesce(%s, analyste) "
                           "WHERE id = %s AND etat = ANY(%s)",
                           (vers, analyste, alerte, list(de)))
            if r.rowcount != 1:
                raise OperationRefusee("transition_impossible",
                                       f"L'alerte {alerte} ne peut pas passer à « {vers} ».")
            cx.execute("INSERT INTO etapes_alerte(alerte, etat, auteur, motif) "
                       "VALUES (%s, %s, %s, %s)", (alerte, vers, auteur, motif))
            emettre(cx, f"alerte.{vers}", "alerte", {"alerte": alerte})

    def prendre(self, alerte: int, analyste: str) -> None:
        self._passer(alerte, ("ouverte",), "en_analyse", analyste, "prise en charge", analyste)

    def classer(self, alerte: int, analyste: str, motif: str) -> None:
        self._passer(alerte, ("en_analyse",), "classee", analyste, motif)

    def proposer_declaration(self, alerte: int, analyste: str, motif: str) -> None:
        self._passer(alerte, ("en_analyse",), "a_valider", analyste, motif)

    def valider_declaration(self, alerte: int, responsable: str, motif: str) -> None:
        """Les quatre yeux : la personne qui valide n'est pas celle qui a proposé."""
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT analyste FROM alertes WHERE id = %s", (alerte,)).fetchone()
        if ligne is None or ligne[0] == responsable:
            raise OperationRefusee("quatre_yeux", "La déclaration doit être validée par une "
                                   "autre personne que l'analyste.")
        self._passer(alerte, ("a_valider",), "declaree", responsable, motif)

    def renvoyer(self, alerte: int, responsable: str, motif: str) -> None:
        self._passer(alerte, ("a_valider",), "en_analyse", responsable, motif)

    def en_retard(self) -> list[int]:
        with self.reserve.connection() as cx:
            return [i for (i,) in cx.execute(
                "SELECT id FROM alertes WHERE etat IN ('ouverte', 'en_analyse', 'a_valider') "
                "AND echeance < %s ORDER BY echeance", (self.horloge(),)).fetchall()]

    def dossier(self, alerte: int) -> list[tuple[str, str, str]]:
        with self.reserve.connection() as cx:
            return [(e, a, m) for e, a, m in cx.execute(
                "SELECT etat, auteur, motif FROM etapes_alerte WHERE alerte = %s "
                "ORDER BY cree_le, ctid", (alerte,)).fetchall()]

    def etiquettes(self) -> list[tuple[str, str, int]]:
        """Pour réentraîner les modèles : (client, jour de l'alerte, 1 si déclarée)."""
        with self.reserve.connection() as cx:
            return [(c, j.date().isoformat(), int(e == "declaree")) for c, j, e in cx.execute(
                "SELECT client, cree_le, etat FROM alertes WHERE etat IN ('classee', 'declaree') "
                "ORDER BY id").fetchall()]
