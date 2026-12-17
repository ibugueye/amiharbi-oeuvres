"""Les outils internes : chaque action est autorisée, motivée et tracée (chapitre 18)."""
import secrets
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from mbokk.backoffice.finance import en_csv, equilibre, totaux
from mbokk.backoffice.roles import PERMISSIONS, PLAFONDS_GESTE, Operateur
from mbokk.evenements import emettre
from mbokk.grand_livre.api import GrandLivre, Ligne, SoldeInsuffisant
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles, masquer_nom

DELAI_RESTITUTION = timedelta(days=7)
VALIDEURS = {"geste": "valider", "fermeture": "fermer"}


def masquer_telephone(tel: str) -> str:
    """+221771234567 devient +221 77 *** ** 67."""
    return f"{tel[:4]} {tel[4:6]} *** ** {tel[-2:]}" if len(tel) > 8 else "***"


class Backoffice:
    def __init__(self, reserve: ConnectionPool, livre: GrandLivre, portefeuilles: Portefeuilles,
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.livre, self.pf, self.horloge = reserve, livre, portefeuilles, horloge

    # -- Opérateurs et journal ------------------------------------------------------------
    def creer_operateur(self, oid: str, nom: str, role: str) -> Operateur:
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO operateurs(id, nom, role) VALUES (%s, %s, %s)",
                       (oid, nom, role))
        return Operateur(oid, nom, role)

    def operateur(self, oid: str) -> Operateur:
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT id, nom, role, actif FROM operateurs WHERE id = %s",
                               (oid,)).fetchone()
        if ligne is None:
            raise OperationRefusee("interdit", "Opérateur inconnu.")
        return Operateur(*ligne)

    @staticmethod
    def _tracer(cx: psycopg.Connection, op: Operateur, action: str, cible: str | None,
                motif: str, detail: dict[str, Any] | None = None) -> None:
        if not motif.strip():
            raise OperationRefusee("motif_obligatoire", "Chaque action doit être motivée.")
        cx.execute("INSERT INTO actions_internes(operateur, action, cible, motif, detail) "
                   "VALUES (%s, %s, %s, %s, %s)",
                   (op.id, action, cible, motif, Jsonb(detail or {})))

    def journal(self, oid: str, cible: str) -> list[tuple[str, str, str]]:
        op = self.operateur(oid)
        op.exiger("lire_journal")
        with self.reserve.connection() as cx:
            return [(o, a, m) for o, a, m in cx.execute(
                "SELECT operateur, action, motif FROM actions_internes WHERE cible = %s "
                "ORDER BY id", (cible,)).fetchall()]

    # -- Service client --------------------------------------------------------------------
    def fiche(self, oid: str, telephone: str, motif: str) -> dict[str, Any]:
        """Ce que voit le conseiller. Ni alerte de fraude, ni déclaration : jamais."""
        op = self.operateur(oid)
        op.exiger("consulter_client")
        c = self.pf.par_telephone(telephone)
        complet = "voir_identite" in PERMISSIONS.get(op.role, frozenset())
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "consulter_client", c.id, motif)
        return {
            "client": c.id,
            "nom": c.nom if complet else masquer_nom(c.nom),
            "telephone": c.telephone if complet else masquer_telephone(c.telephone),
            "niveau": c.niveau, "statut": c.statut,
            "solde": self.livre.solde(c.compte),
            "mouvements": self.livre.releve(c.compte, limite=10),
        }

    def suspendre(self, oid: str, client: str, motif: str) -> None:
        self._statut(oid, client, "suspendu", "suspendre", motif)

    def reactiver(self, oid: str, client: str, motif: str) -> None:
        self._statut(oid, client, "actif", "reactiver", motif)

    def _statut(self, oid: str, client: str, statut: str, permission: str, motif: str) -> None:
        op = self.operateur(oid)
        op.exiger(permission)
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, permission, client, motif)
        self.pf.changer(client, auteur=op.id, statut=statut, motif=motif)

    # -- Geste commercial et quatre yeux ----------------------------------------------------
    def geste(self, oid: str, client: str, montant: int, motif: str) -> dict[str, Any]:
        """Remboursement de frais ou dédommagement, pris sur les produits de Mbokk."""
        op = self.operateur(oid)
        op.exiger("geste")
        if montant <= 0:
            raise OperationRefusee("montant_invalide", "Le montant doit être positif.")
        if montant <= PLAFONDS_GESTE.get(op.role, 0):
            ecriture = self._executer_geste(op, client, montant, motif)
            return {"etat": "executee", "ecriture": ecriture}
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "demander_validation", client, motif,
                         {"action": "geste", "montant": montant})
            ligne = cx.execute("INSERT INTO validations(action, parametres, demandeur, motif) "
                               "VALUES ('geste', %s, %s, %s) RETURNING id",
                               (Jsonb({"client": client, "montant": montant}), op.id,
                                motif)).fetchone()
        assert ligne is not None
        return {"etat": "en_attente", "validation": ligne[0]}

    def _executer_geste(self, op: Operateur, client: str, montant: int, motif: str,
                        cle: str | None = None) -> int:
        c = self.pf.client(client)
        devise = self.pf.devise
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "geste", client, motif, {"montant": montant})
        r = self.livre.passer(cle or f"geste:{secrets.token_hex(8)}", f"Geste commercial : {motif}",
                              [Ligne(f"FRAIS-{devise}", debit=montant),
                               Ligne(c.compte, credit=montant)])
        return r.ecriture_id

    def valider(self, oid: str, validation: int, motif: str) -> dict[str, Any]:
        op = self.operateur(oid)
        with self.reserve.connection() as cx, cx.transaction():
            v = cx.execute("SELECT action, parametres, demandeur, motif FROM validations "
                           "WHERE id = %s AND etat = 'en_attente' FOR UPDATE",
                           (validation,)).fetchone()
            if v is None:
                raise OperationRefusee("transition_impossible", "Rien à valider.")
            action, p, demandeur, motif_initial = v
            # Chaque action a ses valideurs : un geste, la hiérarchie du service client ;
            # une fermeture, une autre personne de la conformité.
            op.exiger(VALIDEURS[action])
            if demandeur == op.id:
                raise OperationRefusee("quatre_yeux", "On ne valide pas sa propre demande.")
            self._tracer(cx, op, "valider", str(validation), motif)
            cx.execute("UPDATE validations SET etat = 'executee', valideur = %s WHERE id = %s",
                       (op.id, validation))
        if action == "fermeture":
            self._fermer(op, p["client"], motif_initial)
            return {"etat": "executee", "client": p["client"]}
        # La clé dérivée de la validation rend l'exécution sûre en cas de nouvelle tentative.
        ecriture = self._executer_geste(self.operateur(demandeur), p["client"], p["montant"],
                                        motif_initial, cle=f"geste:validation:{validation}")
        return {"etat": "executee", "ecriture": ecriture}

    # -- Fermeture d'un compte -------------------------------------------------------------------
    def demander_fermeture(self, oid: str, client: str, motif: str) -> int:
        """Un compte ne se ferme qu'à solde nul, et à quatre yeux. Les données restent
        conservées pendant la durée légale (chapitre 6) : fermer n'est pas effacer."""
        op = self.operateur(oid)
        op.exiger("fermer")
        c = self.pf.client(client)
        solde = self.livre.solde(c.compte)
        if solde != 0:
            raise OperationRefusee("solde_non_nul", f"Solde de {solde} : à restituer à la "
                                   "cliente avant la fermeture.")
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "demander_fermeture", client, motif)
            ligne = cx.execute("INSERT INTO validations(action, parametres, demandeur, motif) "
                               "VALUES ('fermeture', %s, %s, %s) RETURNING id",
                               (Jsonb({"client": client}), op.id, motif)).fetchone()
        assert ligne is not None
        return int(ligne[0])

    def _fermer(self, op: Operateur, client: str, motif: str) -> None:
        if self.livre.solde(self.pf.client(client).compte) != 0:
            raise OperationRefusee("solde_non_nul", "Le solde a changé depuis la demande.")
        self.pf.changer(client, auteur=op.id, statut="ferme", motif=motif)

    def refuser(self, oid: str, validation: int, motif: str) -> None:
        op = self.operateur(oid)
        if not ({"valider", "fermer"} & PERMISSIONS.get(op.role, frozenset())):
            raise OperationRefusee("interdit", "Rien à refuser pour ce rôle.")
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "refuser", str(validation), motif)
            if cx.execute("UPDATE validations SET etat = 'refusee', valideur = %s "
                          "WHERE id = %s AND etat = 'en_attente' AND demandeur <> %s",
                          (op.id, validation, op.id)).rowcount != 1:
                raise OperationRefusee("transition_impossible", "Rien à refuser.")

    # -- Restitution d'un envoi fait par erreur --------------------------------------------
    def ouvrir_restitution(self, oid: str, ecriture: int, motif: str) -> int:
        op = self.operateur(oid)
        op.exiger("ouvrir_restitution")
        lignes = self.livre.lignes(ecriture)
        exp = next((self.pf.par_compte(lg.compte) for lg in lignes if lg.debit > 0
                    and self.pf.par_compte(lg.compte)), None)
        dest = next(((self.pf.par_compte(lg.compte), lg.credit) for lg in lignes
                     if lg.credit > 0 and self.pf.par_compte(lg.compte)), None)
        if exp is None or dest is None or dest[0] is None or dest[0].id == exp.id:
            raise OperationRefusee("pas_un_envoi", "Cette écriture n'est pas un envoi "
                                   "entre deux clients.")
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "ouvrir_restitution", str(ecriture), motif)
            try:
                ligne = cx.execute(
                    "INSERT INTO restitutions(ecriture, expediteur, destinataire, montant, "
                    "ouverte_par, echeance) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                    (ecriture, exp.id, dest[0].id, dest[1], op.id,
                     self.horloge() + DELAI_RESTITUTION)).fetchone()
            except psycopg.errors.UniqueViolation:
                raise OperationRefusee("deja_ouverte", "Une restitution existe déjà pour "
                                       "cet envoi.") from None
            assert ligne is not None
            # Les notifications préviennent le destinataire, sans jamais le menacer.
            emettre(cx, "restitution.demandee", "restitution",
                    {"restitution": ligne[0], "destinataire": dest[0].id, "montant": dest[1]})
        return int(ligne[0])

    def restitutions_a_traiter(self, client: str) -> list[dict[str, Any]]:
        with self.reserve.connection() as cx:
            return [{"restitution": i, "montant": m, "rendu": r, "expediteur": masquer_nom(n)}
                    for i, m, r, n in cx.execute(
                        "SELECT r.id, r.montant, r.rendu, c.nom FROM restitutions r "
                        "JOIN clients c ON c.id = r.expediteur WHERE r.destinataire = %s "
                        "AND r.etat IN ('demandee', 'partielle') ORDER BY r.id",
                        (client,)).fetchall()]

    def accepter_restitution(self, client: str, restitution: int,
                             montant: int | None = None) -> dict[str, Any]:
        """Le destinataire rend tout ou partie. C'est LUI qui agit, avec son code secret."""
        with self.reserve.connection() as cx:
            r = cx.execute("SELECT expediteur, montant, rendu FROM restitutions WHERE id = %s "
                           "AND destinataire = %s AND etat IN ('demandee', 'partielle')",
                           (restitution, client)).fetchone()
        if r is None:
            raise OperationRefusee("restitution_inconnue", "Aucune demande en cours.")
        expediteur, total, rendu = r
        m = total - rendu if montant is None else montant
        if not 0 < m <= total - rendu:
            raise OperationRefusee("montant_invalide", "Montant à rendre invalide.")
        dest, exp = self.pf.client(client), self.pf.client(expediteur)
        try:
            # Clé fondée sur ce qui a déjà été rendu : deux clics simultanés = une écriture.
            self.livre.passer(f"restitution:{restitution}:{rendu}",
                              f"Restitution d'un envoi reçu par erreur ({restitution})",
                              [Ligne(dest.compte, debit=m), Ligne(exp.compte, credit=m)])
        except SoldeInsuffisant:
            raise OperationRefusee("solde_insuffisant", "Solde insuffisant : vous pouvez "
                                   "rendre une partie maintenant.") from None
        with self.reserve.connection() as cx, cx.transaction():
            cx.execute("UPDATE restitutions SET rendu = rendu + %s, etat = CASE WHEN rendu + %s "
                       "= montant THEN 'rendue' ELSE 'partielle' END "
                       "WHERE id = %s AND rendu = %s", (m, m, restitution, rendu))
            emettre(cx, "restitution.acceptee", "restitution",
                    {"restitution": restitution, "montant": m})
        return {"rendu": rendu + m, "reste": total - rendu - m}

    def refuser_restitution(self, client: str, restitution: int) -> None:
        with self.reserve.connection() as cx:
            if cx.execute("UPDATE restitutions SET etat = 'refusee' WHERE id = %s AND "
                          "destinataire = %s AND etat IN ('demandee', 'partielle')",
                          (restitution, client)).rowcount != 1:
                raise OperationRefusee("restitution_inconnue", "Aucune demande en cours.")

    def escalader(self, oid: str, restitution: int, motif: str) -> None:
        """Refus ou silence : le dossier part en médiation ou au service juridique."""
        op = self.operateur(oid)
        op.exiger("escalader_restitution")
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "escalader_restitution", str(restitution), motif)
            if cx.execute("UPDATE restitutions SET etat = 'escaladee' WHERE id = %s AND "
                          "(etat = 'refusee' OR (etat IN ('demandee', 'partielle') "
                          "AND echeance < %s))", (restitution, self.horloge())).rowcount != 1:
                raise OperationRefusee("trop_tot", "Le destinataire a encore le temps de "
                                       "répondre.")


    # -- Finance ----------------------------------------------------------------------------
    def cloture(self, oid: str, jour: date) -> str:
        """Totaux du jour pour la comptabilité, en CSV. Refuse un état déséquilibré."""
        op = self.operateur(oid)
        op.exiger("cloture")
        t = totaux(self.livre, jour)
        ecarts = {d: e for d, e in equilibre(t).items() if e}
        if ecarts:
            raise OperationRefusee("desequilibre", f"Totaux déséquilibrés : {ecarts}")
        with self.reserve.connection() as cx, cx.transaction():
            self._tracer(cx, op, "cloture", jour.isoformat(), "production des totaux",
                         {"lignes": len(t)})
        return en_csv(t, jour)
