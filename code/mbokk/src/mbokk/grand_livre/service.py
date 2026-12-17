"""Service du grand livre sur PostgreSQL (chapitre 9)."""
import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import psycopg
from psycopg_pool import ConnectionPool

from mbokk.evenements import emettre

NATURES = ("passif", "actif", "produit")
DEVISES = ("XOF", "XAF", "EUR")


class EcritureRefusee(Exception):
    """La demande est invalide : rien n'a été enregistré."""


class CompteInconnu(EcritureRefusee):
    pass


class SoldeInsuffisant(EcritureRefusee):
    pass


class CleDejaUtilisee(EcritureRefusee):
    """La clé d'idempotence a déjà servi pour une demande différente."""


class PlafondDepasse(EcritureRefusee):
    """Une limite fixée par l'appelant serait dépassée."""

    def __init__(self, message: str, compte: str, genre: str):
        super().__init__(message)
        self.compte, self.genre = compte, genre      # genre : "solde_max" ou "debits_max"


@dataclass(frozen=True)
class Limite:
    """Limite vérifiée par le grand livre sous le verrou du portefeuille.

    Les valeurs viennent des règles métier de l'appelant (niveau du client,
    réglementation) ; le grand livre ne fait que les appliquer au bon moment."""
    compte: str
    solde_max: int | None = None        # le solde après l'écriture ne dépasse pas ce montant
    debits_max: int | None = None       # total des débits depuis « depuis », écriture comprise
    depuis: datetime | None = None


@dataclass(frozen=True)
class Ligne:
    compte: str
    debit: int = 0
    credit: int = 0


@dataclass(frozen=True)
class Resultat:
    ecriture_id: int
    rejouee: bool          # True : la même demande avait déjà été enregistrée


def empreinte(libelle: str, lignes: list[Ligne]) -> str:
    """Résumé stable du contenu d'une demande : l'ordre des lignes ne compte pas."""
    contenu = [libelle, sorted((l.compte, l.debit, l.credit) for l in lignes)]
    return hashlib.sha256(json.dumps(contenu).encode()).hexdigest()


def verifier_forme(lignes: list[Ligne]) -> None:
    """Contrôles qui ne demandent pas la base : on refuse tôt et clairement."""
    if len(lignes) < 2:
        raise EcritureRefusee("Une écriture a au moins deux lignes")
    for l in lignes:
        if not isinstance(l.debit, int) or not isinstance(l.credit, int):
            raise EcritureRefusee("Les montants sont des entiers")
        if l.debit < 0 or l.credit < 0 or (l.debit > 0) == (l.credit > 0):
            raise EcritureRefusee(f"Ligne {l.compte} : un débit ou un crédit positif, pas les deux")


class GrandLivre:
    def __init__(self, reserve: ConnectionPool, fuseau: str = "Africa/Dakar"):
        self.reserve = reserve
        self.fuseau = fuseau       # le « jour » d'une cellule est son jour local

    # -- Comptes -----------------------------------------------------------------
    def ouvrir_compte(self, code: str, libelle: str, devise: str, nature: str,
                      client: bool = False) -> None:
        """Ouvre un compte. Rouvrir un compte identique ne fait rien : l'appel est idempotent."""
        if devise not in DEVISES or nature not in NATURES:
            raise EcritureRefusee(f"Devise ou nature invalide : {devise}, {nature}")
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO comptes(code, libelle, devise, nature, client) "
                       "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (code) DO NOTHING",
                       (code, libelle, devise, nature, client))
            existant = cx.execute("SELECT devise, nature, client FROM comptes WHERE code = %s",
                                  (code,)).fetchone()
        if existant != (devise, nature, client):
            raise EcritureRefusee(f"Le compte {code} existe déjà avec d'autres attributs")

    def fermer_compte(self, code: str) -> None:
        with self.reserve.connection() as cx, cx.transaction():
            # Verrouiller d'abord : sinon un crédit pourrait arriver entre le calcul
            # du solde et la fermeture.
            cx.execute("SELECT 1 FROM comptes WHERE code = %s FOR UPDATE", (code,))
            if self._solde(cx, code) != 0:
                raise EcritureRefusee(f"Compte {code} : on ne ferme qu'un compte à zéro")
            cx.execute("UPDATE comptes SET ferme = true WHERE code = %s", (code,))

    # -- Écritures ---------------------------------------------------------------
    def passer(self, cle: str, libelle: str, lignes: list[Ligne],
               annule: int | None = None, limites: tuple[Limite, ...] = ()) -> Resultat:
        verifier_forme(lignes)
        resume = empreinte(libelle, lignes)
        codes = sorted({l.compte for l in lignes})
        with self.reserve.connection() as cx, cx.transaction():
            # 1. Verrouiller les portefeuilles touchés, toujours dans le même ordre.
            #    Les comptes internes (frais, cantonnement…) ne sont pas verrouillés :
            #    ils n'ont pas de plancher à protéger, et tout le trafic passe par eux.
            #    La nature « client » d'un compte ne change jamais (déclencheur) : on
            #    peut la lire sans verrou. La fermeture, elle, se relit sous verrou.
            comptes = {code: [client, ferme] for code, client, ferme in cx.execute(
                "SELECT code, client, ferme FROM comptes WHERE code = ANY(%s)", (codes,))}
            inconnus = set(codes) - comptes.keys()
            if inconnus:
                raise CompteInconnu(f"Compte inconnu : {', '.join(sorted(inconnus))}")
            portefeuilles = [c for c in codes if comptes[c][0]]
            if portefeuilles:
                for code, ferme in cx.execute(
                        "SELECT code, ferme FROM comptes WHERE code = ANY(%s) "
                        "ORDER BY code FOR UPDATE", (portefeuilles,)):
                    comptes[code][1] = ferme
            fermes = [c for c in codes if comptes[c][1]]
            if fermes and annule is None:
                raise EcritureRefusee(f"Compte fermé : {', '.join(fermes)}")

            # 2. La clé a-t-elle déjà servi ? ON CONFLICT attend, si besoin, que la
            #    transaction concurrente qui l'utilise se termine.
            ligne = cx.execute(
                "INSERT INTO ecritures(cle, empreinte, libelle, annule) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (cle) DO NOTHING RETURNING id",
                (cle, resume, libelle, annule)).fetchone()
            if ligne is None:
                eid, deja = cx.execute("SELECT id, empreinte FROM ecritures WHERE cle = %s",
                                       (cle,)).fetchone()  # type: ignore[misc]
                if deja != resume:
                    raise CleDejaUtilisee(f"La clé {cle} a déjà servi pour une autre écriture")
                return Resultat(eid, rejouee=True)
            eid = ligne[0]

            # 3. Les lignes, puis le plancher des portefeuilles.
            with cx.cursor() as cur:
                cur.executemany(
                    "INSERT INTO lignes(ecriture_id, compte, debit, credit) "
                    "VALUES (%s, %s, %s, %s)",
                    [(eid, l.compte, l.debit, l.credit) for l in lignes])
            for code in portefeuilles:
                if self._solde(cx, code) < 0:
                    raise SoldeInsuffisant(f"Solde insuffisant sur {code}")
            for lim in limites:
                self._verifier_limite(cx, lim, portefeuilles)
            # 4. L'événement, dans la même transaction : il n'existe que si l'écriture existe.
            emettre(cx, "ecriture.passee", "ecriture", {
                "ecriture": eid, "cle": cle, "libelle": libelle, "annule": annule,
                "lignes": [{"compte": l.compte, "debit": l.debit, "credit": l.credit}
                           for l in lignes]})
        # 5. La validation déclenche le contrôle d'équilibre dans la base.
        return Resultat(eid, rejouee=False)

    def _verifier_limite(self, cx: psycopg.Connection, lim: Limite,
                         verrouilles: list[str]) -> None:
        if lim.compte not in verrouilles:
            raise EcritureRefusee(f"Limite sur {lim.compte} : compte non verrouillé")
        if lim.solde_max is not None and self._solde(cx, lim.compte) > lim.solde_max:
            raise PlafondDepasse(f"{lim.compte} : solde maximal de {lim.solde_max} dépassé",
                                 lim.compte, "solde_max")
        if lim.debits_max is not None:
            total = cx.execute(
                "SELECT coalesce(sum(debit), 0) FROM lignes WHERE compte = %s "
                "AND horodatage >= coalesce(%s, '-infinity'::timestamptz)",
                (lim.compte, lim.depuis)).fetchone()[0]  # type: ignore[index]
            if total > lim.debits_max:
                raise PlafondDepasse(
                    f"{lim.compte} : plafond de sorties de {lim.debits_max} dépassé",
                    lim.compte, "debits_max")

    def annuler(self, ecriture_id: int, cle: str) -> Resultat:
        """Contre-passation : une nouvelle écriture qui inverse l'ancienne."""
        with self.reserve.connection() as cx:
            lignes = [Ligne(c, debit=cr, credit=d) for c, d, cr in cx.execute(
                "SELECT compte, debit, credit FROM lignes WHERE ecriture_id = %s ORDER BY id",
                (ecriture_id,))]
        if not lignes:
            raise EcritureRefusee(f"Écriture {ecriture_id} introuvable")
        try:
            return self.passer(cle, f"Annulation de l'écriture {ecriture_id}", lignes,
                               annule=ecriture_id)
        except psycopg.errors.UniqueViolation:
            raise EcritureRefusee(f"L'écriture {ecriture_id} est déjà annulée") from None

    def lignes(self, ecriture_id: int) -> list[Ligne]:
        """Les lignes d'une écriture, pour l'examiner (chapitre 18)."""
        with self.reserve.connection() as cx:
            return [Ligne(c, debit=d, credit=cr) for c, d, cr in cx.execute(
                "SELECT compte, debit, credit FROM lignes WHERE ecriture_id = %s ORDER BY id",
                (ecriture_id,))]

    def soldes_arretes(self, jour: date) -> dict[str, tuple[str, str, int]]:
        """Pour la clôture : compte -> (nature, devise, solde arrêté) à la fin du jour.
        Le solde est positif dans le sens naturel du compte (débiteur pour un actif)."""
        with self.reserve.connection() as cx:
            return {c: (n, dev, int(d - cr) if n == "actif" else int(cr - d))
                    for c, n, dev, d, cr in cx.execute(
                        "SELECT s.compte, co.nature, co.devise, s.debits, s.credits "
                        "FROM soldes_arretes s JOIN comptes co ON co.code = s.compte "
                        "WHERE s.jour = %s ORDER BY s.compte", (jour,))}

    # -- Soldes ------------------------------------------------------------------
    def solde(self, code: str) -> int:
        with self.reserve.connection() as cx:
            return self._solde(cx, code)

    def _solde(self, cx: psycopg.Connection, code: str) -> int:
        """Dernier solde arrêté, plus les lignes postérieures. Sens normal du compte."""
        ligne = cx.execute(
            "WITH arrete AS ("
            "  SELECT jour, debits, credits FROM soldes_arretes"
            "  WHERE compte = %(c)s ORDER BY jour DESC LIMIT 1) "
            "SELECT co.nature,"
            "  coalesce((SELECT debits FROM arrete), 0) + coalesce(sum(l.debit), 0),"
            "  coalesce((SELECT credits FROM arrete), 0) + coalesce(sum(l.credit), 0) "
            "FROM comptes co LEFT JOIN lignes l ON l.compte = co.code"
            "  AND l.horodatage >= coalesce("
            "    ((SELECT jour FROM arrete) + 1)::timestamp AT TIME ZONE %(f)s, '-infinity') "
            "WHERE co.code = %(c)s GROUP BY co.nature",
            {"c": code, "f": self.fuseau}).fetchone()
        if ligne is None:
            raise CompteInconnu(f"Compte inconnu : {code}")
        nature, debits, credits = ligne
        return int(debits - credits if nature == "actif" else credits - debits)

    def solde_recalcule(self, code: str) -> int:
        """Somme de toutes les lignes, sans soldes arrêtés : la référence."""
        with self.reserve.connection() as cx:
            nature, d, c = cx.execute(
                "SELECT co.nature, coalesce(sum(l.debit), 0), coalesce(sum(l.credit), 0) "
                "FROM comptes co LEFT JOIN lignes l ON l.compte = co.code "
                "WHERE co.code = %s GROUP BY co.nature", (code,)).fetchone()  # type: ignore[misc]
        return int(d - c if nature == "actif" else c - d)

    # -- Arrêtés de fin de journée ---------------------------------------------------
    MARGE = timedelta(minutes=15)   # plus longue que la durée maximale d'une transaction

    def arreter(self, jour: date, maintenant: datetime | None = None) -> int:
        """Enregistre le solde cumulé de chaque compte à la fin du jour (heure locale)."""
        with self.reserve.connection() as cx, cx.transaction():
            fin = cx.execute("SELECT (%s::date + 1)::timestamp AT TIME ZONE %s",
                             (jour, self.fuseau)).fetchone()[0]  # type: ignore[index]
            if maintenant is None:
                maintenant = cx.execute("SELECT now()").fetchone()[0]  # type: ignore[index]
            if maintenant < fin + self.MARGE:
                raise EcritureRefusee(
                    f"Trop tôt pour arrêter le {jour} : attendre {fin + self.MARGE}")
            cur = cx.execute(
                "INSERT INTO soldes_arretes(compte, jour, debits, credits) "
                "SELECT co.code, %s, coalesce(sum(l.debit), 0), coalesce(sum(l.credit), 0) "
                "FROM comptes co LEFT JOIN lignes l ON l.compte = co.code AND l.horodatage < %s "
                "GROUP BY co.code ON CONFLICT DO NOTHING", (jour, fin))
            return cur.rowcount

    def verifier_arretes(self) -> list[str]:
        """Recalcule chaque solde arrêté à partir des lignes. Liste vide = tout est juste."""
        with self.reserve.connection() as cx:
            return [f"{compte} au {jour} : arrêté {d}/{c}, recalculé {rd}/{rc}"
                    for compte, jour, d, c, rd, rc in cx.execute(
                        "SELECT s.compte, s.jour, s.debits, s.credits,"
                        "  coalesce(sum(l.debit), 0), coalesce(sum(l.credit), 0) "
                        "FROM soldes_arretes s LEFT JOIN lignes l ON l.compte = s.compte"
                        "  AND l.horodatage < (s.jour + 1)::timestamp AT TIME ZONE %s "
                        "GROUP BY s.compte, s.jour, s.debits, s.credits "
                        "HAVING s.debits <> coalesce(sum(l.debit), 0)"
                        "    OR s.credits <> coalesce(sum(l.credit), 0)", (self.fuseau,))]

    # -- Relevé et balance ---------------------------------------------------------
    def releve(self, code: str, limite: int = 50,
               avant: int | None = None) -> list[dict[str, object]]:
        """Mouvements du plus récent au plus ancien, avec le solde après chacun.

        La pagination se fait par identifiant de ligne (« avant »), pas par numéro de
        page : une nouvelle opération ne décale pas les pages déjà lues."""
        with self.reserve.connection() as cx:
            lignes = cx.execute(
                "SELECT * FROM ("
                "  SELECT l.id AS ligne, e.id AS ecriture, e.libelle, l.horodatage, m.montant,"
                "    sum(m.montant) OVER (ORDER BY l.id) AS solde_apres"
                "  FROM lignes l JOIN ecritures e ON e.id = l.ecriture_id"
                "  JOIN comptes co ON co.code = l.compte"
                "  CROSS JOIN LATERAL (SELECT CASE WHEN co.nature = 'actif'"
                "    THEN l.debit - l.credit ELSE l.credit - l.debit END AS montant) m"
                "  WHERE l.compte = %s) r "
                "WHERE %s::bigint IS NULL OR r.ligne < %s ORDER BY r.ligne DESC LIMIT %s",
                (code, avant, avant, limite)).fetchall()
        return [{"ligne": lid, "ecriture": eid, "libelle": lib, "horodatage": h.isoformat(),
                 "mouvement": int(m), "solde_apres": int(s)}
                for lid, eid, lib, h, m, s in lignes]

    def balance(self) -> dict[str, tuple[int, int]]:
        """Total des débits et des crédits par devise : ils doivent être égaux."""
        with self.reserve.connection() as cx:
            return {dev: (int(d), int(c)) for dev, d, c in cx.execute(
                "SELECT co.devise, sum(l.debit), sum(l.credit) FROM lignes l "
                "JOIN comptes co ON co.code = l.compte GROUP BY co.devise ORDER BY 1")}
