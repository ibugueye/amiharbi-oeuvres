"""Envois et réceptions par les rails de paiement (chapitre 11).

Un envoi externe avance d'état en état. Chaque étape suit la même règle :
1. faire l'action, de manière idempotente (écriture avec une clé, ordre avec notre référence) ;
2. enregistrer le nouvel état, seulement si l'état n'a pas changé entre-temps.
Si le programme s'arrête entre les deux, la reprise refait l'action sans effet nouveau."""
import json
import random
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from mbokk import jetons
from mbokk.evenements import emettre
from mbokk.grand_livre.api import GrandLivre, Ligne, PlafondDepasse, SoldeInsuffisant
from mbokk.paiements.rails import (
    Correspondance,
    DelaiDepasse,
    Ordre,
    Rail,
    Reponse,
    Statut,
)
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles
from mbokk.suspensions import SortiesSuspendues, exiger_sorties_ouvertes
from mbokk.suspensions import actives as suspensions_actives

TRANSITIONS = {
    "cree": {"reserve", "annule"},
    "reserve": {"envoye", "annule"},
    "envoye": {"confirme", "echoue"},
    "echoue": {"annule"},
    "confirme": set(),
    "annule": set(),
}
DUREE_DEVIS = timedelta(minutes=5)
BAIL = timedelta(seconds=30)            # temps réservé à un travailleur pour traiter un paiement
A_EXAMINER_APRES = timedelta(hours=24)  # au-delà, une personne regarde (contrôle du chapitre 5)


@dataclass(frozen=True)
class ConfigRail:
    rail: Rail
    compte_reglement: str                        # ex. PISPI-XOF
    compte_transit: str                          # ex. TRANSIT-XOF
    frais: Callable[[int, int, date], int]       # (montant, cumul du jour, jour) -> frais


def attente(tentatives: int) -> timedelta:
    """Attente avant le prochain essai : croissante, plafonnée, avec un peu de hasard."""
    secondes = min(5 * 2 ** tentatives, 600)
    return timedelta(seconds=secondes * random.uniform(0.8, 1.2))


class Paiements:
    def __init__(self, reserve: ConnectionPool, livre: GrandLivre, portefeuilles: Portefeuilles,
                 rails: dict[str, ConfigRail], secret: bytes,
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.livre, self.pf = reserve, livre, portefeuilles
        self.rails, self.secret, self.horloge = rails, secret, horloge

    def _config(self, rail: str) -> ConfigRail:
        if rail not in self.rails:
            raise OperationRefusee("rail_indisponible", f"Rail {rail} indisponible ici")
        return self.rails[rail]

    # -- 1. Le devis : frais et vérification du bénéficiaire, sans rien débiter ------------
    def devis(self, client_id: str, rail: str, beneficiaire: str, nom: str,
              montant: int) -> tuple[dict[str, Any], str]:
        cfg = self._config(rail)
        client = self.pf.client(client_id)
        self.pf.verifier_actif(client)
        if montant <= 0:
            raise OperationRefusee("montant_invalide", "Le montant doit être positif")
        verif = cfg.rail.verifier_beneficiaire(beneficiaire, nom)
        frais = cfg.frais(montant, self.cumul_du_jour(client_id, rail), self.horloge().date())
        self.pf.limite_sortie(client, montant + frais)        # plafond par opération
        devis = {"id": f"P-{secrets.token_hex(5).upper()}",
                 "client": client_id, "rail": rail, "beneficiaire": beneficiaire, "nom": nom,
                 "montant": montant, "frais": frais, "total": montant + frais,
                 "correspondance": verif.correspondance.value, "nom_connu": verif.nom_connu,
                 "expire_le": int((self.horloge() + DUREE_DEVIS).timestamp())}
        return devis, jetons.signer(devis, self.secret)

    def cumul_du_jour(self, client_id: str, rail: str) -> int:
        """Envois du jour par ce rail, hors envois échoués ou annulés (jour UTC, Dakar)."""
        debut = self.horloge().replace(hour=0, minute=0, second=0, microsecond=0)
        with self.reserve.connection() as cx:
            return int(cx.execute(
                "SELECT coalesce(sum(montant), 0) FROM paiements WHERE client = %s "
                "AND rail = %s AND cree_le >= %s AND etat NOT IN ('echoue', 'annule')",
                (client_id, rail, debut)).fetchone()[0])  # type: ignore[index]

    # -- 2. L'émission : créer le paiement, puis le faire avancer ---------------------------
    def emettre(self, client_id: str, jeton: str, accepte_risque: bool = False) -> str:
        """Crée le paiement (une seule fois par devis) et le fait avancer. Renvoie son état."""
        try:
            d = jetons.lire(jeton, self.secret)
        except jetons.JetonInvalide:
            raise OperationRefusee("devis_invalide", "Devis invalide ou modifié") from None
        if d["client"] != client_id:
            raise OperationRefusee("devis_invalide", "Ce devis n'est pas le vôtre")
        if self.horloge().timestamp() > d["expire_le"]:
            raise OperationRefusee("devis_expire", "Devis expiré : recommencez")
        if d["correspondance"] in (Correspondance.NON.value, Correspondance.IMPOSSIBLE.value) \
                and not accepte_risque:
            raise OperationRefusee("beneficiaire_non_verifie",
                                   "Le nom ne correspond pas au compte du bénéficiaire. "
                                   "Vérifiez avant de confirmer.")
        cfg = self._config(d["rail"])
        with self.reserve.connection() as cx:
            try:
                exiger_sorties_ouvertes(cx)
            except SortiesSuspendues:
                # Message neutre : la cliente n'a pas à connaître la raison (chapitre 20).
                raise OperationRefusee("service_indisponible", "Les envois vers les autres "
                                       "réseaux sont momentanément indisponibles.") from None
            cx.execute("INSERT INTO paiements(id, client, rail, devise, montant, frais, "
                       "beneficiaire, nom_beneficiaire) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                       "ON CONFLICT (id) DO NOTHING",
                       (d["id"], client_id, d["rail"], cfg.rail.devise, d["montant"],
                        d["frais"], d["beneficiaire"], d["nom"]))
        return self.avancer(d["id"])

    def etat(self, pid: str) -> dict[str, Any]:
        # Un curseur à lignes nommées, sans toucher au réglage de la connexion partagée.
        with self.reserve.connection() as cx, cx.cursor(row_factory=dict_row) as cur:
            p = cur.execute("SELECT * FROM paiements WHERE id = %s", (pid,)).fetchone()
        if p is None:
            raise OperationRefusee("paiement_introuvable", "Paiement introuvable")
        return p

    # -- 3. La machine à états ------------------------------------------------------------
    def avancer(self, pid: str, forcer: bool = False) -> str:
        """Fait avancer le paiement autant que possible, puis renvoie son état.

        forcer : interroger le rail une fois même si l'heure du prochain essai n'est pas
        venue (c'est le cas du travailleur, qui a pris un bail sur ce paiement)."""
        for _ in range(10):
            p = self.etat(pid)
            if forcer and p["etat"] == "envoye":
                forcer = False
                self._interroger(p)
                continue
            if p["etat"] == "cree":
                self._reserver(p)
            elif p["etat"] == "reserve":
                self._envoyer(p)
            elif p["etat"] == "echoue":
                self._annuler(p)
            elif p["etat"] == "envoye" and p["prochain_essai"] <= self.horloge():
                self._interroger(p)
            else:
                break        # état final, ou en attente du rail
        return str(self.etat(pid)["etat"])

    def _transition(self, pid: str, de: str, vers: str, detail: str = "",
                    **colonnes: Any) -> bool:
        """Change l'état si, et seulement si, il vaut encore « de ». Renvoie False sinon."""
        if vers not in TRANSITIONS[de]:
            raise ValueError(f"Transition interdite : {de} -> {vers}")
        affectations = "".join(f", {c} = %({c})s" for c in colonnes)
        with self.reserve.connection() as cx, cx.transaction():
            n = cx.execute(f"UPDATE paiements SET etat = %(vers)s, maj_le = now(){affectations} "  # noqa: S608
                           "WHERE id = %(id)s AND etat = %(de)s",
                           {"vers": vers, "id": pid, "de": de, **colonnes}).rowcount
            if n:
                cx.execute("INSERT INTO paiements_evenements(paiement, de, vers, detail) "
                           "VALUES (%s, %s, %s, %s)", (pid, de, vers, detail))
                emettre(cx, f"paiement.{vers}", "paiement", {"paiement": pid, "de": de})
        return n == 1

    def _planifier(self, p: dict[str, Any], detail: str) -> None:
        """Pas de réponse définitive : on réessaiera plus tard, et on alerte si cela dure."""
        trop_long = self.horloge() - p["cree_le"] > A_EXAMINER_APRES
        with self.reserve.connection() as cx, cx.transaction():
            cx.execute("UPDATE paiements SET tentatives = tentatives + 1, prochain_essai = %s, "
                       "a_examiner = %s, maj_le = now() WHERE id = %s",
                       (self.horloge() + attente(p["tentatives"]), trop_long, p["id"]))
            cx.execute("INSERT INTO paiements_evenements(paiement, de, vers, detail) "
                       "VALUES (%s, %s, %s, %s)", (p["id"], p["etat"], p["etat"], detail))

    def _reserver(self, p: dict[str, Any]) -> None:
        cfg = self._config(p["rail"])
        client = self.pf.client(p["client"])
        total = p["montant"] + p["frais"]
        try:
            r = self.livre.passer(f"reserve:{p['id']}", f"Envoi {p['rail']} en cours", [
                Ligne(client.compte, debit=total), Ligne(cfg.compte_transit, credit=total)],
                limites=(self.pf.limite_sortie(client, total),))
        except (SoldeInsuffisant, PlafondDepasse, OperationRefusee) as e:
            self._transition(p["id"], "cree", "annule", detail=str(e), motif=str(e))
            return
        self._transition(p["id"], "cree", "reserve", ecriture_reservation=r.ecriture_id)

    def _envoyer(self, p: dict[str, Any]) -> None:
        with self.reserve.connection() as cx:
            if suspensions_actives(cx):
                # Fonds réservés, ordre retenu : il partira à la levée de la suspension.
                self._planifier(p, "sorties suspendues")
                return
        cfg = self._config(p["rail"])
        ordre = Ordre(p["id"], p["montant"], p["devise"], p["beneficiaire"],
                      p["nom_beneficiaire"])
        try:
            reponse = cfg.rail.envoyer(ordre)       # aucun verrou, aucune transaction ouverte
        except DelaiDepasse:
            if self._transition(p["id"], "reserve", "envoye", "délai dépassé : statut inconnu"):
                self._planifier(self.etat(p["id"]), "à interroger")
            return
        if self._transition(p["id"], "reserve", "envoye", reponse.statut.value,
                            reference_rail=reponse.reference_rail):
            self._traiter(self.etat(p["id"]), reponse)

    def _interroger(self, p: dict[str, Any]) -> None:
        cfg = self._config(p["rail"])
        try:
            reponse = cfg.rail.interroger(p["id"])
            if reponse.statut is Statut.INCONNU:
                # Le rail n'a jamais reçu l'ordre : on le renvoie, avec la même référence.
                reponse = cfg.rail.envoyer(Ordre(p["id"], p["montant"], p["devise"],
                                                 p["beneficiaire"], p["nom_beneficiaire"]))
        except DelaiDepasse:
            self._planifier(p, "rail injoignable")
            return
        self._traiter(p, reponse)

    def _traiter(self, p: dict[str, Any], reponse: Reponse) -> None:
        if reponse.statut is Statut.ACCEPTE:
            self._confirmer(p)
        elif reponse.statut is Statut.REFUSE:
            self._transition(p["id"], "envoye", "echoue", reponse.motif or "",
                             motif=reponse.motif)
        else:
            self._planifier(p, "en cours chez le rail")

    def _confirmer(self, p: dict[str, Any]) -> None:
        cfg = self._config(p["rail"])
        lignes = [Ligne(cfg.compte_transit, debit=p["montant"] + p["frais"]),
                  Ligne(cfg.compte_reglement, credit=p["montant"])]
        if p["frais"]:
            lignes.append(Ligne(f"FRAIS-{p['devise']}", credit=p["frais"]))
        r = self.livre.passer(f"confirme:{p['id']}", f"Envoi {p['rail']} confirmé", lignes)
        self._transition(p["id"], "envoye", "confirme", ecriture_finale=r.ecriture_id)

    def _annuler(self, p: dict[str, Any]) -> None:
        r = self.livre.annuler(p["ecriture_reservation"], f"annule:{p['id']}")
        self._transition(p["id"], "echoue", "annule", "fonds rendus au client",
                         ecriture_finale=r.ecriture_id)

    # -- 4. Le travailleur de fond ----------------------------------------------------------
    def traiter_en_attente(self, limite: int = 50) -> int:
        """Reprend les paiements dont l'heure est venue. Plusieurs travailleurs peuvent
        tourner en même temps : chacun prend un bail sur ce qu'il traite."""
        with self.reserve.connection() as cx, cx.transaction():
            ids = [i for (i,) in cx.execute(
                "UPDATE paiements SET prochain_essai = %(bail)s WHERE id IN ("
                "  SELECT id FROM paiements WHERE etat IN ('cree', 'reserve', 'envoye', 'echoue')"
                "  AND prochain_essai <= %(maintenant)s ORDER BY prochain_essai LIMIT %(n)s"
                "  FOR UPDATE SKIP LOCKED) RETURNING id",
                {"bail": self.horloge() + BAIL, "maintenant": self.horloge(), "n": limite})]
        for pid in ids:
            self.avancer(pid, forcer=True)
        return len(ids)

    # -- 5. Les réceptions ----------------------------------------------------------------
    def recevoir(self, rail: str, corps: bytes, signature: str) -> dict[str, Any]:
        """Fonds reçus d'un autre établissement. Gratuit pour le client, et idempotent."""
        cfg = self._config(rail)
        if not cfg.rail.verifier_notification(corps, signature):
            raise OperationRefusee("signature_invalide", "Notification non authentifiée")
        n = json.loads(corps)
        with self.reserve.connection() as cx:
            deja = cx.execute("SELECT statut, motif FROM receptions WHERE rail = %s "
                              "AND reference = %s", (rail, n["reference"])).fetchone()
        if deja:
            return {"statut": deja[0], "motif": deja[1]}       # même notification : même réponse
        statut, motif, ecriture, client_id = "creditee", None, None, None
        try:
            client = self.pf.par_telephone(n["alias"])
            client_id = client.id
            self.pf.verifier_actif(client)
            ecriture = self.livre.passer(
                f"reception:{rail}:{n['reference']}", f"Reçu de {n['expediteur']}",
                [Ligne(cfg.compte_reglement, debit=n["montant"]),
                 Ligne(client.compte, credit=n["montant"])],
                limites=self.pf.limites_avoirs(client)).ecriture_id
        except (OperationRefusee, PlafondDepasse) as e:
            statut, motif = "rejetee", getattr(e, "code", "plafond_avoirs")
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO receptions(rail, reference, client, montant, statut, motif, "
                       "ecriture) VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                       (rail, n["reference"], client_id, n["montant"], statut, motif, ecriture))
        return {"statut": statut, "motif": motif}

    # -- 6. Le rapprochement avec le relevé du rail ----------------------------------------
    def rapprocher(self, rail: str, releve: list[tuple[str, int]]) -> list[str]:
        """Compare les envois confirmés chez Mbokk avec ce que le rail dit avoir exécuté."""
        with self.reserve.connection() as cx:
            chez_nous = {pid: (etat, montant) for pid, etat, montant in cx.execute(
                "SELECT id, etat, montant FROM paiements WHERE rail = %s", (rail,))}
        ecarts, vus = [], set()
        for ref, montant in releve:
            vus.add(ref)
            etat, notre_montant = chez_nous.get(ref, ("inconnu", None))
            if etat != "confirme":
                ecarts.append(f"{ref} : exécuté par le rail, « {etat} » chez Mbokk")
            elif notre_montant != montant:
                ecarts.append(f"{ref} : {montant} chez le rail, {notre_montant} chez Mbokk")
        ecarts += [f"{pid} : confirmé chez Mbokk, absent du relevé du rail"
                   for pid, (etat, _) in chez_nous.items() if etat == "confirme" and pid not in vus]
        return ecarts
