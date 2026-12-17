"""Cartes virtuelles prépayées : émission, autorisation, compensation (chapitre 12).

Le cycle d'un paiement par carte a deux temps, séparés de un à plusieurs jours :
1. l'autorisation : le commerçant demande, Mbokk décide en quelques centaines de
   millisecondes et bloque le montant sur le portefeuille ;
2. la compensation : le commerçant présente la transaction, Mbokk débite pour de bon
   et libère l'éventuelle différence."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_FLOOR, Decimal
from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from mbokk.cartes.processeur import SimulateurProcesseur
from mbokk.grand_livre.api import GrandLivre, Ligne, PlafondDepasse, SoldeInsuffisant
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles

PLAFOND_JOUR_DEFAUT = 200_000         # F CFA, illustratif
PLAFOND_JOUR_MAX = {2: 500_000, 3: 2_000_000}
TAUX_ETRANGER = Decimal("0.01")       # frais sur les achats hors de la zone, illustratif
MCC_INTERDITS = {"7995": "jeux d'argent"}
MCC_BLOCAGE_LONG = {"7011", "7512"}   # hôtels, location de voitures : 30 jours au lieu de 7


@dataclass(frozen=True)
class Carte:
    id: str
    client: str
    jeton: str
    derniers_chiffres: str
    expire_fin: date
    statut: str
    plafond_jour: int
    en_ligne: bool
    etranger: bool


@dataclass(frozen=True)
class Decision:
    approuvee: bool
    motif: str | None = None


class Cartes:
    def __init__(self, reserve: ConnectionPool, livre: GrandLivre, portefeuilles: Portefeuilles,
                 processeur: SimulateurProcesseur, pays: str = "SN", devise: str = "XOF",
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.livre, self.pf, self.proc = reserve, livre, portefeuilles, processeur
        self.pays, self.devise, self.horloge = pays, devise, horloge
        self.attente, self.reglement = f"CARTES-ATTENTE-{devise}", f"CARTES-{devise}"
        self.creances, self.frais = f"CREANCES-CARTES-{devise}", f"FRAIS-{devise}"

    # -- Émission et gestion par la cliente ---------------------------------------------
    def emettre(self, client_id: str) -> Carte:
        client = self.pf.client(client_id)
        self.pf.verifier_actif(client)
        if client.niveau < 2:
            raise OperationRefusee("niveau_insuffisant",
                                   "La carte demande le niveau 2 d'identification")
        with self.reserve.connection() as cx:
            if cx.execute("SELECT 1 FROM cartes WHERE client = %s AND statut <> 'fermee'",
                          (client_id,)).fetchone():
                raise OperationRefusee("carte_existante", "Vous avez déjà une carte")
        creee = self.proc.creer_carte(self.horloge().date())
        cid = "K-" + creee.jeton[-10:].upper()
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO cartes(id, client, jeton, derniers_chiffres, expire_fin, "
                       "plafond_jour) VALUES (%s, %s, %s, %s, %s, %s)",
                       (cid, client_id, creee.jeton, creee.derniers_chiffres, creee.expire_fin,
                        PLAFOND_JOUR_DEFAUT))
        return self.carte(cid)

    def carte(self, cid: str) -> Carte:
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT id, client, jeton, derniers_chiffres, expire_fin, "
                               "statut, plafond_jour, en_ligne, etranger FROM cartes "
                               "WHERE id = %s", (cid,)).fetchone()
        if ligne is None:
            raise OperationRefusee("carte_inconnue", "Carte inconnue")
        return Carte(*ligne)

    def regler(self, client_id: str, cid: str, statut: str | None = None,
               en_ligne: bool | None = None, etranger: bool | None = None,
               plafond_jour: int | None = None) -> Carte:
        """La cliente bloque, débloque ou règle sa carte, avec effet immédiat."""
        carte = self.carte(cid)
        if carte.client != client_id or carte.statut == "fermee":
            raise OperationRefusee("carte_inconnue", "Carte inconnue")
        if statut not in (None, "active", "bloquee", "fermee"):
            raise OperationRefusee("statut_invalide", "Statut invalide")
        if plafond_jour is not None:
            maximum = PLAFOND_JOUR_MAX.get(self.pf.client(client_id).niveau, 0)
            if not 0 < plafond_jour <= maximum:
                raise OperationRefusee("plafond_invalide", f"Plafond entre 1 et {maximum} F")
        with self.reserve.connection() as cx:
            cx.execute("UPDATE cartes SET statut = coalesce(%s, statut), "
                       "en_ligne = coalesce(%s, en_ligne), etranger = coalesce(%s, etranger), "
                       "plafond_jour = coalesce(%s, plafond_jour) WHERE id = %s",
                       (statut, en_ligne, etranger, plafond_jour, cid))
        return self.carte(cid)

    # -- Autorisation -------------------------------------------------------------------
    def autoriser(self, m: dict[str, Any]) -> Decision:
        """Répond au processeur : approuvée ou refusée, avec un motif. Idempotent."""
        deja = self._autorisation(m["id"])
        if deja:
            return Decision(deja["statut"] != "refusee", deja["motif"])
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT id FROM cartes WHERE jeton = %s", (m["jeton"],)).fetchone()
        if ligne is None:
            return Decision(False, "carte_inconnue")
        etranger = m["pays"] != self.pays
        frais = int((Decimal(m["montant"]) * TAUX_ETRANGER).to_integral_value(ROUND_FLOOR)) \
            if etranger else 0
        total = m["montant"] + frais
        maintenant = self.horloge()
        jours = 30 if m["mcc"] in MCC_BLOCAGE_LONG else 7
        with self.reserve.connection() as cx, cx.transaction():
            # Verrou sur la carte : deux autorisations simultanées ne dépassent pas son plafond.
            carte = Carte(*cx.execute(
                "SELECT id, client, jeton, derniers_chiffres, expire_fin, statut, plafond_jour, "
                "en_ligne, etranger FROM cartes WHERE id = %s FOR UPDATE",
                (ligne[0],)).fetchone())  # type: ignore[misc]
            deja_jour = cx.execute(
                "SELECT coalesce(sum(montant + frais), 0) FROM autorisations WHERE carte = %s "
                "AND statut IN ('approuvee', 'compensee') AND recue_le >= %s",
                (carte.id, maintenant - timedelta(days=1))).fetchone()[0]  # type: ignore[index]
            motif = self._regles(carte, m, etranger, total, int(deja_jour))
            ecriture = None
            if motif is None:
                client = self.pf.client(carte.client)
                try:
                    ecriture = self.livre.passer(
                        f"carte-blocage:{m['id']}", f"Carte : {m['commercant']}",
                        [Ligne(client.compte, debit=total), Ligne(self.attente, credit=total)],
                        limites=(self.pf.limite_sortie(client, total),)).ecriture_id
                except SoldeInsuffisant:
                    motif = "solde_insuffisant"
                except (PlafondDepasse, OperationRefusee):
                    motif = "plafond_client"
            cx.execute(
                "INSERT INTO autorisations(id, carte, montant, frais, montant_origine, "
                "devise_origine, commercant, mcc, pays, statut, motif, ecriture_blocage, "
                "expire_le) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (id) DO NOTHING",
                (m["id"], carte.id, m["montant"], frais, m["montant_origine"],
                 m["devise_origine"], m["commercant"], m["mcc"], m["pays"],
                 "refusee" if motif else "approuvee", motif, ecriture,
                 maintenant + timedelta(days=jours)))
        return Decision(motif is None, motif)

    def _regles(self, carte: Carte, m: dict[str, Any], etranger: bool, total: int,
                deja_jour: int) -> str | None:
        """La première règle qui refuse donne le motif ; None si tout est accepté."""
        client = self.pf.client(carte.client)
        if carte.statut != "active":
            return "carte_bloquee"
        if self.horloge().date() > carte.expire_fin:
            return "carte_expiree"
        if client.statut != "actif":
            return "client_inactif"
        if m["mcc"] in MCC_INTERDITS:
            return "categorie_interdite"
        if m["en_ligne"] and not carte.en_ligne:
            return "en_ligne_desactive"
        if m["en_ligne"] and not m["authentifie"]:
            return "authentification_requise"
        if etranger and not carte.etranger:
            return "etranger_desactive"
        if deja_jour + total > carte.plafond_jour:
            return "plafond_carte"
        return None

    def _autorisation(self, aid: str) -> dict[str, Any] | None:
        with self.reserve.connection() as cx, cx.cursor(row_factory=dict_row) as cur:
            return cur.execute("SELECT * FROM autorisations WHERE id = %s", (aid,)).fetchone()

    def _changer(self, aid: str, de: str, vers: str, **colonnes: Any) -> bool:
        affectations = "".join(f", {c} = %({c})s" for c in colonnes)
        with self.reserve.connection() as cx:
            return cx.execute(f"UPDATE autorisations SET statut = %(vers)s{affectations} "  # noqa: S608
                              "WHERE id = %(id)s AND statut = %(de)s",
                              {"vers": vers, "id": aid, "de": de, **colonnes}).rowcount == 1

    # -- Annulation et expiration des blocages ------------------------------------------
    def annuler(self, aid: str) -> None:
        """Le commerçant annule avant de présenter la transaction : on libère le blocage."""
        a = self._autorisation(aid)
        if a is None or a["statut"] != "approuvee":
            return
        r = self.livre.annuler(a["ecriture_blocage"], f"carte-annulation:{aid}")
        self._changer(aid, "approuvee", "annulee", ecriture_finale=r.ecriture_id)

    def expirer(self) -> int:
        """Libère les blocages jamais présentés. Une présentation tardive reste possible."""
        with self.reserve.connection() as cx:
            ids = [i for (i,) in cx.execute(
                "SELECT id FROM autorisations WHERE statut = 'approuvee' AND expire_le < %s",
                (self.horloge(),))]
        for aid in ids:
            a = self._autorisation(aid)
            assert a is not None
            r = self.livre.annuler(a["ecriture_blocage"], f"carte-expiration:{aid}")
            self._changer(aid, "approuvee", "expiree", ecriture_finale=r.ecriture_id)
        return len(ids)

    # -- Compensation ---------------------------------------------------------------------
    def compenser(self, aid: str, montant_final: int) -> None:
        """Le commerçant présente la transaction : Mbokk doit payer, quoi qu'il arrive."""
        a = self._autorisation(aid)
        if a is None:
            raise OperationRefusee("autorisation_inconnue", "Autorisation inconnue")
        if a["statut"] == "compensee":
            return                                           # présentation répétée
        carte = self.carte(a["carte"])
        client = self.pf.client(carte.client)
        frais = int((Decimal(montant_final) * TAUX_ETRANGER).to_integral_value(ROUND_FLOOR)) \
            if a["pays"] != self.pays else 0
        du = montant_final + frais
        bloque = a["montant"] + a["frais"] if a["statut"] == "approuvee" else 0
        lignes = [Ligne(self.reglement, credit=montant_final)]
        if frais:
            lignes.append(Ligne(self.frais, credit=frais))
        if bloque:
            lignes.append(Ligne(self.attente, debit=bloque))
        if bloque > du:
            lignes.append(Ligne(client.compte, credit=bloque - du))     # rendre la différence
        manque = du - bloque
        cle = f"carte-compensation:{aid}"
        try:
            if manque > 0:
                lignes.append(Ligne(client.compte, debit=manque))
            r = self.livre.passer(cle, f"Carte : {a['commercant']}", lignes)
        except SoldeInsuffisant:
            # Le portefeuille ne couvre pas le complément : Mbokk paie quand même le
            # commerçant, enregistre une créance sur la cliente et bloque la carte.
            disponible = self.livre.solde(client.compte)
            lignes = [lg for lg in lignes if lg.compte != client.compte or lg.credit]
            if disponible:
                lignes.append(Ligne(client.compte, debit=disponible))
            lignes.append(Ligne(self.creances, debit=manque - disponible))
            r = self.livre.passer(cle, f"Carte : {a['commercant']} (créance)", lignes)
            self.regler(carte.client, carte.id, statut="bloquee")
        self._changer(aid, a["statut"], "compensee", montant_final=montant_final,
                      ecriture_finale=r.ecriture_id)

    def rembourser(self, aid: str, montant: int, reference: str) -> int:
        """Le commerçant rembourse un achat : l'argent revient sur le portefeuille."""
        a = self._autorisation(aid)
        if a is None or a["statut"] != "compensee":
            raise OperationRefusee("autorisation_inconnue", "Achat introuvable")
        client = self.pf.client(self.carte(a["carte"]).client)
        return self.livre.passer(f"carte-remboursement:{reference}",
                                 f"Remboursement : {a['commercant']}",
                                 [Ligne(self.reglement, debit=montant),
                                  Ligne(client.compte, credit=montant)]).ecriture_id
