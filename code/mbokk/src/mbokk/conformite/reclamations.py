"""Le registre des réclamations (chapitre 21).

Toute expression de mécontentement est une réclamation, quel que soit le canal. Elle
est enregistrée, reçoit un accusé de réception et une réponse dans des délais annoncés,
et laisse une trace que le régulateur peut demander. Les délais ci-dessous sont des
réglages : ils s'alignent sur la circulaire de la Commission bancaire en vigueur
(n° 005-2026/CB/CS depuis le 1er janvier 2027) et sur les conditions générales."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any

from psycopg_pool import ConnectionPool

from mbokk.backoffice.api import Backoffice
from mbokk.evenements import emettre
from mbokk.portefeuilles.api import OperationRefusee

CATEGORIES = {"envoi", "retrait", "frais", "carte", "tontine", "credit", "compte",
              "fraude", "service", "autre"}
ISSUES = {"fondee", "partiellement_fondee", "non_fondee"}


@dataclass(frozen=True)
class Delais:
    accuse: timedelta = timedelta(days=2)       # réglage : à aligner sur les textes
    reponse: timedelta = timedelta(days=15)     # réglage : à aligner sur les textes


RECOURS = ("Si cette réponse ne vous satisfait pas, vous pouvez saisir gratuitement la "
           "médiation de l'Observatoire de la qualité des services financiers (OQSF).")


class Reclamations:
    def __init__(self, reserve: ConnectionPool, backoffice: Backoffice,
                 delais: Delais | None = None,
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.bo, self.horloge = reserve, backoffice, horloge
        self.delais = delais or Delais()

    def enregistrer(self, client: str, canal: str, categorie: str, description: str) -> int:
        if categorie not in CATEGORIES:
            categorie = "autre"                  # on n'écarte jamais une réclamation
        if not description.strip():
            raise OperationRefusee("description_vide", "Décrivez votre réclamation.")
        maintenant = self.horloge()
        with self.reserve.connection() as cx, cx.transaction():
            ligne = cx.execute(
                "INSERT INTO reclamations(client, canal, categorie, description, recue_le, "
                "echeance_accuse, echeance_reponse) VALUES (%s, %s, %s, %s, %s, %s, %s) "
                "RETURNING id",
                (client, canal, categorie, description[:2_000], maintenant,
                 maintenant + self.delais.accuse, maintenant + self.delais.reponse)).fetchone()
            assert ligne is not None
            emettre(cx, "reclamation.recue", "reclamation",
                    {"reclamation": ligne[0], "categorie": categorie, "canal": canal})
        return int(ligne[0])

    def accuser(self, oid: str, rid: int) -> None:
        op = self.bo.operateur(oid)
        op.exiger("traiter_reclamation")
        with self.reserve.connection() as cx, cx.transaction():
            if cx.execute("UPDATE reclamations SET accusee_le = %s, traitee_par = %s "
                          "WHERE id = %s AND accusee_le IS NULL",
                          (self.horloge(), op.id, rid)).rowcount != 1:
                raise OperationRefusee("transition_impossible", "Déjà accusée ou inconnue.")
            emettre(cx, "reclamation.accusee", "reclamation", {"reclamation": rid})

    def repondre(self, oid: str, rid: int, issue: str, reponse: str) -> str:
        """Enregistre la réponse ; renvoie le texte envoyé à la cliente, recours compris."""
        op = self.bo.operateur(oid)
        op.exiger("traiter_reclamation")
        if issue not in ISSUES or not reponse.strip():
            raise OperationRefusee("reponse_invalide", "Issue et réponse obligatoires.")
        texte = f"{reponse.strip()}\n\n{RECOURS}"
        with self.reserve.connection() as cx, cx.transaction():
            # Répondre vaut accusé de réception si celui-ci n'a pas été envoyé.
            if cx.execute("UPDATE reclamations SET repondue_le = %s, issue = %s, reponse = %s, "
                          "traitee_par = %s, accusee_le = coalesce(accusee_le, %s) "
                          "WHERE id = %s AND repondue_le IS NULL",
                          (self.horloge(), issue, texte, op.id, self.horloge(),
                           rid)).rowcount != 1:
                raise OperationRefusee("transition_impossible", "Déjà répondue ou inconnue.")
            emettre(cx, "reclamation.repondue", "reclamation",
                    {"reclamation": rid, "issue": issue})
        return texte

    def contester(self, client: str, rid: int) -> None:
        with self.reserve.connection() as cx:
            if cx.execute("UPDATE reclamations SET contestee_le = %s WHERE id = %s "
                          "AND client = %s AND repondue_le IS NOT NULL AND contestee_le IS NULL",
                          (self.horloge(), rid, client)).rowcount != 1:
                raise OperationRefusee("transition_impossible", "Rien à contester.")

    def de(self, client: str) -> list[dict[str, Any]]:
        with self.reserve.connection() as cx:
            return [{"reclamation": i, "categorie": c, "recue_le": r.isoformat(),
                     "reponse_attendue_avant": e.isoformat(), "reponse": rep}
                    for i, c, r, e, rep in cx.execute(
                        "SELECT id, categorie, recue_le, echeance_reponse, reponse "
                        "FROM reclamations WHERE client = %s ORDER BY id", (client,)).fetchall()]

    def en_retard(self) -> dict[str, list[int]]:
        maintenant = self.horloge()
        with self.reserve.connection() as cx:
            accuse = [i for (i,) in cx.execute(
                "SELECT id FROM reclamations WHERE accusee_le IS NULL AND echeance_accuse < %s "
                "ORDER BY id", (maintenant,)).fetchall()]
            reponse = [i for (i,) in cx.execute(
                "SELECT id FROM reclamations WHERE repondue_le IS NULL "
                "AND echeance_reponse < %s ORDER BY id", (maintenant,)).fetchall()]
        return {"accuse": accuse, "reponse": reponse}

    def statistiques(self, oid: str, du: datetime, au: datetime) -> dict[str, Any]:
        """Pour le reporting et, surtout, pour corriger les causes."""
        op = self.bo.operateur(oid)
        op.exiger("statistiques_reclamations")
        with self.reserve.connection() as cx:
            lignes = cx.execute(
                "SELECT categorie, canal, issue, recue_le, repondue_le, echeance_reponse, "
                "contestee_le FROM reclamations WHERE recue_le >= %s AND recue_le < %s",
                (du, au)).fetchall()
        repondues = [r for r in lignes if r[4] is not None]
        par_cat: dict[str, int] = {}
        for r in lignes:
            par_cat[r[0]] = par_cat.get(r[0], 0) + 1
        return {
            "recues": len(lignes),
            "repondues": len(repondues),
            "par_categorie": dict(sorted(par_cat.items(), key=lambda x: -x[1])),
            "part_fondees": round(sum(r[2] != "non_fondee" for r in repondues)
                                  / len(repondues), 3) if repondues else None,
            "delai_median_jours": round(median((r[4] - r[3]).total_seconds() / 86_400
                                               for r in repondues), 1) if repondues else None,
            "hors_delai": sum(1 for r in repondues if r[4] > r[5]),
            "contestees": sum(1 for r in lignes if r[6] is not None),
        }
