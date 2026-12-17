"""Le registre des écarts de conformité (chapitre 21).

Un écart trouvé par Mbokk elle-même, inscrit, expliqué et corrigé, montre un dispositif
qui fonctionne. Le même écart trouvé par une mission de contrôle montre le contraire.
Chaque recommandation d'une mission devient aussi une ligne de ce registre."""
from datetime import date

from psycopg_pool import ConnectionPool

from mbokk.backoffice.api import Backoffice
from mbokk.portefeuilles.api import OperationRefusee


class Ecarts:
    def __init__(self, reserve: ConnectionPool, backoffice: Backoffice):
        self.reserve, self.bo = reserve, backoffice

    def constater(self, oid: str, titre: str, origine: str, gravite: int, constat: str,
                  cause: str, plan: str, responsable: str, echeance: date) -> int:
        op = self.bo.operateur(oid)
        op.exiger("calendrier")
        if not all(x.strip() for x in (titre, constat, cause, plan, responsable)):
            raise OperationRefusee("ecart_incomplet", "Constat, cause, plan et responsable "
                                   "sont obligatoires.")
        with self.reserve.connection() as cx:
            ligne = cx.execute(
                "INSERT INTO ecarts(titre, origine, gravite, constat, cause, plan, responsable, "
                "echeance, constate_par) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
                "RETURNING id",
                (titre, origine, gravite, constat, cause, plan, responsable, echeance,
                 op.id)).fetchone()
        assert ligne is not None
        return int(ligne[0])

    def clore(self, oid: str, eid: int, preuve: str) -> None:
        """Un écart se clôt sur preuve, et pas par la personne qui l'a constaté."""
        op = self.bo.operateur(oid)
        op.exiger("calendrier")
        if not preuve.strip():
            raise OperationRefusee("preuve_obligatoire", "Une preuve est obligatoire.")
        with self.reserve.connection() as cx:
            if cx.execute("UPDATE ecarts SET clos_le = now(), clos_par = %s, preuve = %s "
                          "WHERE id = %s AND clos_le IS NULL AND constate_par <> %s",
                          (op.id, preuve, eid, op.id)).rowcount != 1:
                raise OperationRefusee("transition_impossible", "Écart inconnu, déjà clos, "
                                       "ou constaté par vous-même.")

    def ouverts(self, jour: date) -> list[dict[str, object]]:
        with self.reserve.connection() as cx:
            return [{"ecart": i, "titre": t, "gravite": g, "responsable": r,
                     "echeance": e, "en_retard": e < jour}
                    for i, t, g, r, e in cx.execute(
                        "SELECT id, titre, gravite, responsable, echeance FROM ecarts "
                        "WHERE clos_le IS NULL ORDER BY gravite, echeance").fetchall()]
