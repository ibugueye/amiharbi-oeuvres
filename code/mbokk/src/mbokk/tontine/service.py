"""La tontine digitale de Mbokk (chapitre 13).

Le cercle garde ses règles et sa présidente. Mbokk remplace la trésorière et le cahier :
les cotisations vont dans un séquestre, la cagnotte part automatiquement quand le tour
est complet, et chaque membre voit qui a payé."""
import random
import secrets
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from mbokk.grand_livre.api import GrandLivre, Ligne, PlafondDepasse, SoldeInsuffisant
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles

PARITE_EUR_XOF = Decimal("655.957")       # parité fixe entre l'euro et le franc CFA
TAUX_CHANGE = Decimal("0.01")             # frais de change sur une cotisation en euros


def tirer_ordre(membres: list[str], graine: str) -> list[str]:
    """Tirage reproductible : mêmes membres, même graine, même ordre (chapitre 3).
    Les membres sont d'abord triés, pour que l'ordre d'inscription ne compte pas."""
    ordre = sorted(membres)
    random.Random(graine).shuffle(ordre)
    return ordre


def eur_pour_xof(montant_xof: int) -> int:
    """Centimes d'euro nécessaires pour obtenir au moins ce montant en francs CFA."""
    return int((Decimal(montant_xof) * 100 / PARITE_EUR_XOF).to_integral_value(ROUND_CEILING))


def xof_vers_eur(montant_xof: int) -> int:
    """Centimes d'euro obtenus pour un montant en francs CFA, arrondis vers le bas."""
    return int((Decimal(montant_xof) * 100 / PARITE_EUR_XOF).to_integral_value(ROUND_FLOOR))


class Tontines:
    def __init__(self, reserve: ConnectionPool, livre: GrandLivre, portefeuilles: Portefeuilles,
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.livre, self.pf, self.horloge = reserve, livre, portefeuilles, horloge

    # -- Lecture ------------------------------------------------------------------------
    def _un(self, requete: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
        with self.reserve.connection() as cx, cx.cursor(row_factory=dict_row) as cur:
            return cur.execute(requete, params).fetchone()

    def _tous(self, requete: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
        with self.reserve.connection() as cx, cx.cursor(row_factory=dict_row) as cur:
            return cur.execute(requete, params).fetchall()

    def cercle(self, cid: str) -> dict[str, Any]:
        c = self._un("SELECT * FROM cercles WHERE id = %s", (cid,))
        if c is None:
            raise OperationRefusee("cercle_inconnu", "Cercle inconnu")
        return c

    def cercles_de(self, client: str) -> list[dict[str, Any]]:
        return self._tous("SELECT c.id, c.nom, c.cotisation FROM cercles c JOIN membres m "
                          "ON m.cercle = c.id WHERE m.client = %s AND c.statut = 'en_cours' "
                          "ORDER BY c.nom", (client,))

    def _membres(self, cid: str) -> list[dict[str, Any]]:
        return self._tous("SELECT * FROM membres WHERE cercle = %s ORDER BY rang, client", (cid,))

    # -- Création et constitution du cercle ---------------------------------------------------
    def creer(self, presidente: str, nom: str, cotisation: int, periodicite_jours: int,
              taille: int, mode_ordre: str = "tirage") -> str:
        client = self.pf.client(presidente)
        self.pf.verifier_actif(client)
        cid = "T-" + secrets.token_hex(4).upper()
        compte = f"SEQ-{cid}"
        devise = self._devise(client.compte)
        # Le séquestre est marqué « client » : il est verrouillé et ne peut jamais être
        # négatif. Le grand livre refusera de verser plus que ce qui a été cotisé.
        self.livre.ouvrir_compte(compte, f"Séquestre du cercle {nom}", devise, "passif",
                                 client=True)
        with self.reserve.connection() as cx, cx.transaction():
            cx.execute("INSERT INTO cercles(id, nom, presidente, devise, cotisation, "
                       "periodicite_jours, taille, mode_ordre, compte) "
                       "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                       (cid, nom, presidente, devise, cotisation, periodicite_jours, taille,
                        mode_ordre, compte))
            cx.execute("INSERT INTO membres(cercle, client) VALUES (%s, %s)", (cid, presidente))
        return cid

    def ajouter(self, cid: str, presidente: str, telephone: str) -> str:
        """Seule la présidente ajoute des membres, et seulement avant le premier tour."""
        c = self.cercle(cid)
        if c["presidente"] != presidente:
            raise OperationRefusee("pas_presidente", "Seule la présidente ajoute des membres")
        if c["statut"] != "ouverture":
            raise OperationRefusee("cercle_demarre", "Le cercle a déjà commencé")
        membre = self.pf.par_telephone(telephone)
        with self.reserve.connection() as cx, cx.transaction():
            # Verrou sur le cercle : deux ajouts simultanés ne dépassent pas la taille.
            cx.execute("SELECT 1 FROM cercles WHERE id = %s FOR UPDATE", (cid,))
            nb = cx.execute("SELECT count(*) FROM membres WHERE cercle = %s",
                            (cid,)).fetchone()[0]  # type: ignore[index]
            if nb >= c["taille"]:
                raise OperationRefusee("cercle_complet", "Le cercle est complet")
            cx.execute("INSERT INTO membres(cercle, client) VALUES (%s, %s) "
                       "ON CONFLICT DO NOTHING", (cid, membre.id))
        return membre.id

    def demarrer(self, cid: str, presidente: str, debut: date, graine: str | None = None,
                 ordre: list[str] | None = None) -> list[str]:
        """Fixe l'ordre de passage et le calendrier des tours."""
        c = self.cercle(cid)
        if c["presidente"] != presidente or c["statut"] != "ouverture":
            raise OperationRefusee("demarrage_impossible", "Démarrage impossible")
        membres = [m["client"] for m in self._membres(cid)]
        if len(membres) != c["taille"]:
            raise OperationRefusee("cercle_incomplet", "Le cercle n'est pas complet")
        if c["mode_ordre"] == "tirage":
            graine = graine or secrets.token_hex(8)
            ordre = tirer_ordre(membres, graine)
        elif ordre is None or sorted(ordre) != sorted(membres):
            raise OperationRefusee("ordre_invalide", "L'ordre doit contenir chaque membre une fois")
        with self.reserve.connection() as cx, cx.transaction():
            for rang, membre in enumerate(ordre, start=1):
                cx.execute("UPDATE membres SET rang = %s WHERE cercle = %s AND client = %s",
                           (rang, cid, membre))
                cx.execute("INSERT INTO tours(cercle, numero, beneficiaire, echeance) "
                           "VALUES (%s, %s, %s, %s)",
                           (cid, rang, membre,
                            debut + timedelta(days=(rang - 1) * c["periodicite_jours"])))
            n = cx.execute("UPDATE cercles SET statut = 'en_cours', debut = %s, graine = %s "
                           "WHERE id = %s AND statut = 'ouverture'", (debut, graine, cid)).rowcount
            if n != 1:
                raise OperationRefusee("demarrage_impossible", "Le cercle a déjà démarré")
        return ordre

    # -- Cotiser ------------------------------------------------------------------------------
    def cotiser(self, cid: str, membre: str) -> dict[str, Any]:
        """Paie la plus ancienne cotisation due par ce membre, puis tente le versement."""
        c = self.cercle(cid)
        if c["statut"] != "en_cours":
            raise OperationRefusee("cercle_inactif", "Ce cercle n'est pas en cours")
        if self._un("SELECT 1 FROM membres WHERE cercle = %s AND client = %s",
                    (cid, membre)) is None:
            raise OperationRefusee("pas_membre", "Vous n'êtes pas membre de ce cercle")
        tour = self._un(
            "SELECT t.numero, t.echeance FROM tours t WHERE t.cercle = %s AND NOT EXISTS ("
            "  SELECT 1 FROM cotisations k WHERE k.cercle = t.cercle AND k.tour = t.numero"
            "  AND k.membre = %s) ORDER BY t.numero LIMIT 1", (cid, membre))
        if tour is None:
            raise OperationRefusee("rien_a_payer", "Toutes vos cotisations sont payées")
        client = self.pf.client(membre)
        self.pf.verifier_actif(client)
        lignes, paye, devise_payee = self._lignes_cotisation(c, client)
        cle = f"cotisation:{cid}:{tour['numero']}:{membre}"
        try:
            r = self.livre.passer(cle, f"Cotisation {c['nom']}, tour {tour['numero']}", lignes)
        except SoldeInsuffisant:
            raise OperationRefusee("solde_insuffisant", "Solde insuffisant") from None
        en_retard = self.horloge().date() > tour["echeance"]
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO cotisations(cercle, tour, membre, montant, montant_paye, "
                       "devise_payee, ecriture, en_retard, payee_le) "
                       "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                       (cid, tour["numero"], membre, c["cotisation"], paye, devise_payee,
                        r.ecriture_id, en_retard, self.horloge()))
        self.verser_si_complet(cid)
        return {"tour": tour["numero"], "paye": paye, "devise": devise_payee,
                "en_retard": en_retard}

    def _lignes_cotisation(self, c: dict[str, Any],
                           client: Any) -> tuple[list[Ligne], int, str]:
        devise_membre = self._devise(client.compte)
        if devise_membre == c["devise"]:
            return ([Ligne(client.compte, debit=c["cotisation"]),
                     Ligne(c["compte"], credit=c["cotisation"])], c["cotisation"], c["devise"])
        if (devise_membre, c["devise"]) != ("EUR", "XOF"):
            raise OperationRefusee("devise_non_geree", "Conversion non prise en charge")
        # Cercle mixte : la membre paie en euros, le cercle reçoit des francs CFA.
        # Chaque devise s'équilibre de son côté, par les comptes de position de change.
        eur = eur_pour_xof(c["cotisation"])
        frais = int((Decimal(eur) * TAUX_CHANGE).to_integral_value(ROUND_FLOOR))
        return ([Ligne(client.compte, debit=eur + frais), Ligne("FRAIS-EUR", credit=frais),
                 Ligne("FX-EUR", credit=eur),
                 Ligne("FX-XOF", debit=c["cotisation"]),
                 Ligne(c["compte"], credit=c["cotisation"])], eur + frais, "EUR")

    def _devise(self, compte: str) -> str:
        with self.reserve.connection() as cx:
            return str(cx.execute("SELECT devise FROM comptes WHERE code = %s",
                                  (compte,)).fetchone()[0])  # type: ignore[index]

    # -- Verser la cagnotte ---------------------------------------------------------------------
    def verser_si_complet(self, cid: str) -> int | None:
        """Verse la cagnotte du plus ancien tour ouvert, s'il est complet. Idempotent."""
        c = self.cercle(cid)
        tour = self._un("SELECT * FROM tours WHERE cercle = %s AND statut = 'ouvert' "
                        "ORDER BY numero LIMIT 1", (cid,))
        if tour is None:
            return None
        payees = self._un("SELECT count(*) AS n FROM cotisations WHERE cercle = %s AND tour = %s",
                          (cid, tour["numero"]))
        if payees is None or payees["n"] < c["taille"]:
            return None                                    # on attend les retardataires
        cagnotte = c["cotisation"] * c["taille"]
        benef = self.pf.client(tour["beneficiaire"])
        if self._devise(benef.compte) == c["devise"]:
            lignes = [Ligne(c["compte"], debit=cagnotte), Ligne(benef.compte, credit=cagnotte)]
        else:
            eur = xof_vers_eur(cagnotte)
            lignes = [Ligne(c["compte"], debit=cagnotte), Ligne("FX-XOF", credit=cagnotte),
                      Ligne("FX-EUR", debit=eur), Ligne(benef.compte, credit=eur)]
        try:
            r = self.livre.passer(f"versement:{cid}:{tour['numero']}",
                                  f"Cagnotte {c['nom']}, tour {tour['numero']}", lignes,
                                  limites=self.pf.limites_avoirs(benef))
        except PlafondDepasse:
            # Cas rare : la cagnotte ferait dépasser le plafond des avoirs. Le versement
            # attend ; la bénéficiaire est invitée à retirer ou à transférer une partie.
            return None
        with self.reserve.connection() as cx, cx.transaction():
            cx.execute("UPDATE tours SET statut = 'verse', ecriture = %s, verse_le = now() "
                       "WHERE cercle = %s AND numero = %s AND statut = 'ouvert'",
                       (r.ecriture_id, cid, tour["numero"]))
            if tour["numero"] == c["taille"]:
                cx.execute("UPDATE cercles SET statut = 'termine' WHERE id = %s", (cid,))
        return r.ecriture_id

    # -- Échéances, prélèvements, transparence ------------------------------------------------
    def choisir_prelevement(self, cid: str, membre: str, actif: bool) -> None:
        with self.reserve.connection() as cx:
            cx.execute("UPDATE membres SET prelevement_auto = %s WHERE cercle = %s "
                       "AND client = %s", (actif, cid, membre))

    def echeances(self, cid: str) -> list[str]:
        """À l'échéance : prélève ceux qui l'ont choisi, renvoie la liste des retardataires."""
        c = self.cercle(cid)
        tour = self._un("SELECT * FROM tours WHERE cercle = %s AND statut = 'ouvert' "
                        "ORDER BY numero LIMIT 1", (cid,))
        if tour is None or self.horloge().date() < tour["echeance"]:
            return []
        manquants = [m for (m,) in self._sans_cotisation(cid, tour["numero"])]
        for m in manquants:
            if self._un("SELECT prelevement_auto AS p FROM membres WHERE cercle = %s "
                        "AND client = %s", (cid, m))["p"]:  # type: ignore[index]
                try:
                    self.cotiser(cid, m)
                except OperationRefusee:
                    pass                                   # solde insuffisant : reste en retard
        restants = [m for (m,) in self._sans_cotisation(cid, tour["numero"])]
        self.verser_si_complet(c["id"])
        return restants

    def _sans_cotisation(self, cid: str, tour: int) -> list[tuple[str]]:
        with self.reserve.connection() as cx:
            return cx.execute(
                "SELECT m.client FROM membres m WHERE m.cercle = %s AND NOT EXISTS ("
                "  SELECT 1 FROM cotisations k WHERE k.cercle = m.cercle AND k.tour = %s"
                "  AND k.membre = m.client) ORDER BY m.client", (cid, tour)).fetchall()

    def tableau(self, cid: str, demandeur: str) -> list[dict[str, Any]]:
        """Ce que voit chaque membre : pour chaque tour, qui a payé et qui manque."""
        if self._un("SELECT 1 FROM membres WHERE cercle = %s AND client = %s",
                    (cid, demandeur)) is None:
            raise OperationRefusee("pas_membre", "Réservé aux membres du cercle")
        tours = self._tous("SELECT numero, beneficiaire, echeance, statut FROM tours "
                           "WHERE cercle = %s ORDER BY numero", (cid,))
        for t in tours:
            t["payes"] = [m for (m,) in self._payes(cid, t["numero"])]
            t["manquants"] = [m for (m,) in self._sans_cotisation(cid, t["numero"])]
        return tours

    def _payes(self, cid: str, tour: int) -> list[tuple[str]]:
        with self.reserve.connection() as cx:
            return cx.execute("SELECT membre FROM cotisations WHERE cercle = %s AND tour = %s "
                              "ORDER BY membre", (cid, tour)).fetchall()

    def ponctualite(self, client: str) -> dict[str, int]:
        """L'historique qui alimentera le score de crédit (chapitre 16)."""
        r = self._un(
            "SELECT count(*) FILTER (WHERE NOT en_retard) AS a_l_heure,"
            "       count(*) FILTER (WHERE en_retard) AS en_retard FROM cotisations "
            "WHERE membre = %s", (client,))
        assert r is not None
        return {"a_l_heure": int(r["a_l_heure"]), "en_retard": int(r["en_retard"])}

    def retards(self, client: str, jour: date) -> list[int]:
        """Retard de chaque cotisation due avant le jour J, tel qu'on le voyait ce jour-là
        (chapitre 16). Une cotisation payée après J était, le jour J, encore impayée."""
        with self.reserve.connection() as cx:
            lignes = cx.execute(
                "SELECT t.echeance, c.payee_le::date FROM tours t "
                "JOIN membres m ON m.cercle = t.cercle AND m.client = %s "
                "LEFT JOIN cotisations c ON c.cercle = t.cercle AND c.tour = t.numero "
                "AND c.membre = m.client WHERE t.echeance < %s ORDER BY t.echeance",
                (client, jour)).fetchall()
        return [max(0, (min(payee or jour, jour) - echeance).days) for echeance, payee in lignes]

    # -- Santé des cercles -------------------------------------------------------------------
    def sante(self) -> list[dict[str, Any]]:
        """Un indicateur par cercle en cours : ponctualité, attente des bénéficiaires."""
        return self._tous(
            "SELECT c.id, c.nom,"
            "  count(k.*) AS cotisations,"
            "  round(100.0 * count(k.*) FILTER (WHERE NOT k.en_retard)"
            "        / nullif(count(k.*), 0)) AS pct_a_l_heure,"
            "  (SELECT count(*) FROM tours t WHERE t.cercle = c.id AND t.statut = 'verse')"
            "    AS tours_verses,"
            "  (SELECT max(t.verse_le::date - t.echeance) FROM tours t"
            "    WHERE t.cercle = c.id AND t.statut = 'verse') AS pire_attente_jours "
            "FROM cercles c LEFT JOIN cotisations k ON k.cercle = c.id "
            "WHERE c.statut = 'en_cours' GROUP BY c.id, c.nom ORDER BY pct_a_l_heure", ())
