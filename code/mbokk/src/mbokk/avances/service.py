"""Paiements marchands et avance sur encaissements (chapitre 25).

Le commerçant reçoit une avance de l'IMF partenaire, calculée sur ses encaissements
passés. Il la rembourse sans échéancier fixe : une part de chacun de ses encaissements
est prélevée jusqu'à ce que le dû soit payé. Les bonnes semaines remboursent davantage,
les mauvaises moins. Mbokk ne prête pas : elle instruit, verse et prélève pour l'IMF.

Pas de frais fixes : dans l'UEMOA, le coût d'un crédit ne doit pas dépasser le taux de
l'usure (24 % l'an pour les institutions de microfinance). Un frais fixe remboursé vite
le dépasserait. Des intérêts courent donc chaque jour sur le reste, à un taux annuel
inférieur au plafond, et chaque prélèvement les paie d'abord."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from psycopg_pool import ConnectionPool

from mbokk.grand_livre.api import GrandLivre, Ligne, PlafondDepasse, SoldeInsuffisant
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles


@dataclass(frozen=True)
class Regles:
    """Les paramètres du produit, validés par le comité de crédit de l'IMF."""
    commission: Decimal = Decimal("0.008")      # payée par le commerçant (chapitre 22)
    taux_annuel: Decimal = Decimal("0.22")      # intérêts sur le reste, sous l'usure (24 %)
    part_du_mensuel: Decimal = Decimal("0.4")   # avance au plus égale à 40 % d'un mois
    plafond: int = 1_000_000
    plancher: int = 25_000
    anciennete_min: int = 90                    # jours depuis le premier encaissement
    jours_actifs_min: int = 45                  # jours avec encaissement, sur 90
    baisse_max: Decimal = Decimal("0.4")        # chute des 30 derniers jours tolérée
    taux_min: Decimal = Decimal("0.05")
    taux_max: Decimal = Decimal("0.20")
    jours_cible: int = 75                       # remboursement visé, en jours
    duree_max: int = 120                        # au-delà : revue par l'IMF


@dataclass(frozen=True)
class Historique:
    """Ce que l'on sait d'un commerçant, sur les 90 derniers jours."""
    total_90: int
    total_30: int
    jours_actifs: int
    anciennete: int

    @property
    def mensuel(self) -> int:
        return self.total_90 // 3

    @property
    def tendance(self) -> Decimal:
        """Rapport entre les 30 derniers jours et la moyenne mensuelle des 90 jours."""
        return Decimal(self.total_30 * 3) / self.total_90 if self.total_90 else Decimal(0)


REGLES = Regles()
SECONDES_PAR_AN = Decimal(365 * 86_400)


@dataclass(frozen=True)
class Offre:
    montant: int
    cout_estime: int        # intérêts si le remboursement suit le rythme actuel
    taux: Decimal           # part prélevée sur chaque encaissement
    raisons: tuple[str, ...]

    @property
    def possible(self) -> bool:
        return self.montant > 0


def arrondi(x: Decimal) -> int:
    return int(x.to_integral_value(ROUND_HALF_UP))


def interets(principal: int, taux_annuel: Decimal, secondes: float) -> int:
    return arrondi(Decimal(principal) * taux_annuel * Decimal(secondes) / SECONDES_PAR_AN)


def calculer_offre(h: Historique, r: Regles = REGLES) -> Offre:
    """Règles lisibles, comme la grille du chapitre 16 : chaque refus a sa raison."""
    raisons = []
    if h.anciennete < r.anciennete_min:
        raisons.append(f"moins de {r.anciennete_min} jours d'encaissements avec Mbokk")
    if h.jours_actifs < r.jours_actifs_min:
        raisons.append(f"moins de {r.jours_actifs_min} jours d'activité sur les 90 derniers")
    if h.total_90 and h.tendance < 1 - r.baisse_max:
        raisons.append("encaissements en forte baisse ce dernier mois")
    brut = min(Decimal(h.mensuel) * r.part_du_mensuel, Decimal(r.plafond))
    montant = int(brut) // 5_000 * 5_000
    if montant < r.plancher:
        raisons.append("encaissements trop faibles pour une avance utile")
    if raisons:
        return Offre(0, 0, Decimal(0), tuple(raisons))
    # Remboursement linéaire en jours_cible : le reste moyen vaut la moitié du montant.
    cout = arrondi(Decimal(montant) * r.taux_annuel * r.jours_cible / 365 / 2)
    # Taux choisi pour rembourser en jours_cible au rythme actuel des encaissements.
    net_par_jour = Decimal(h.mensuel) * (1 - r.commission) / 30
    taux = Decimal(montant + cout) / (net_par_jour * r.jours_cible)
    taux = min(max(taux, r.taux_min), r.taux_max).quantize(Decimal("0.001"))
    return Offre(montant, cout, taux, ())


def jours_pour_rembourser(montant: int, taux: Decimal, journaliers: list[int],
                          taux_annuel: Decimal = REGLES.taux_annuel,
                          commission: Decimal = REGLES.commission) -> tuple[int | None, int, int]:
    """Simulation jour par jour : (jours pour solder ou None, intérêts payés, reste dû)."""
    principal, courus, payes = montant, 0, 0
    for jour, ventes in enumerate(journaliers, start=1):
        courus += interets(principal, taux_annuel, 86_400)
        net = ventes - arrondi(Decimal(ventes) * commission)
        p = min(principal + courus, arrondi(Decimal(net) * taux))
        pi = min(courus, p)
        courus, principal, payes = courus - pi, principal - (p - pi), payes + pi
        if principal == 0 and courus == 0:
            return jour, payes, 0
    return None, payes, principal + courus


class Avances:
    def __init__(self, reserve: ConnectionPool, livre: GrandLivre, pf: Portefeuilles,
                 devise: str = "XOF", regles: Regles = REGLES,
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.livre, self.pf, self.regles = reserve, livre, pf, regles
        self.devise, self.horloge = devise, horloge
        self.compte_imf, self.compte_frais = f"IMF-{devise}", f"FRAIS-{devise}"
        # Le compte de l'IMF chez Mbokk ne peut jamais être négatif : pas d'avance sans fonds.
        livre.ouvrir_compte(self.compte_imf, "Fonds de l'IMF partenaire", devise, "passif",
                            client=True)
        livre.ouvrir_compte(self.compte_frais, "Frais encaissés", devise, "produit")

    def approvisionner_imf(self, montant: int, cle: str) -> int:
        """L'IMF vire des fonds sur le compte de cantonnement de Mbokk."""
        return self.livre.passer(f"imf:{cle}", "Fonds versés par l'IMF partenaire", [
            Ligne(f"CANT-{self.devise}", debit=montant),
            Ligne(self.compte_imf, credit=montant)]).ecriture_id

    # -- Payer un commerçant --------------------------------------------------------------
    def encaisser(self, payeur_id: str, commercant_tel: str, montant: int,
                  cle: str) -> dict[str, Any]:
        """Paiement chez un commerçant ; prélève sur son avance en cours, s'il en a une."""
        if montant <= 0:
            raise OperationRefusee("montant_invalide", "Le montant doit être un entier positif")
        payeur, commercant = self.pf.client(payeur_id), self.pf.par_telephone(commercant_tel)
        if payeur.id == commercant.id:
            raise OperationRefusee("meme_compte", "On ne se paie pas soi-même")
        self.pf.verifier_actif(payeur)
        self.pf.verifier_actif(commercant)
        commission = arrondi(Decimal(montant) * self.regles.commission)
        with self.reserve.connection() as cx, cx.transaction():
            deja = cx.execute("SELECT montant, commission, prelevement, avance, ecriture "
                              "FROM encaissements WHERE cle = %s", (cle,)).fetchone()
            if deja:                               # rejeu : la même réponse, rien de plus
                return {"montant": deja[0], "commission": deja[1], "prelevement": deja[2],
                        "avance": deja[3], "ecriture": deja[4]}
            # Le verrou sur l'avance sérialise les encaissements d'un même commerçant :
            # deux paiements simultanés ne prélèvent pas deux fois le même reste.
            av = cx.execute("SELECT id, taux, principal, interets, calcule_le, taux_annuel "
                            "FROM avances WHERE commercant = %s AND statut = 'en_cours' "
                            "FOR UPDATE", (commercant.id,)).fetchone()
            maintenant = self.horloge()
            prelevement, principal, courus = 0, 0, 0
            if av:
                ecoule = max(0.0, (maintenant - av[4]).total_seconds())
                principal = int(av[2])
                courus = int(av[3]) + interets(principal, Decimal(av[5]), ecoule)
                prelevement = min(principal + courus,
                                  arrondi(Decimal(montant - commission) * Decimal(av[1])))
            lignes = [Ligne(payeur.compte, debit=montant),
                      Ligne(commercant.compte, credit=montant - commission - prelevement),
                      Ligne(self.compte_frais, credit=commission)]
            if prelevement:
                lignes.append(Ligne(self.compte_imf, credit=prelevement))
            lignes = [l for l in lignes if l.debit or l.credit]
            try:
                r = self.livre.passer(f"encaissement:{cle}", f"Paiement chez {commercant.nom}",
                                      lignes, limites=self.pf.limites_avoirs(commercant))
            except SoldeInsuffisant:
                raise OperationRefusee("solde_insuffisant", "Solde insuffisant") from None
            except PlafondDepasse:
                raise OperationRefusee("plafond_avoirs", "Le portefeuille du commerçant ne "
                                       "peut pas recevoir ce montant") from None
            cx.execute("INSERT INTO encaissements(cle, commercant, payeur, montant, "
                       "commission, prelevement, avance, ecriture, le) "
                       "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                       (cle, commercant.id, payeur.id, montant, commission, prelevement,
                        av[0] if prelevement and av else None, r.ecriture_id, maintenant))
            if av:
                # Le prélèvement paie d'abord les intérêts courus, puis le principal.
                pi = min(courus, prelevement)
                principal, courus = principal - (prelevement - pi), courus - pi
                solde = principal == 0 and courus == 0
                cx.execute("UPDATE avances SET principal = %s, interets = %s, calcule_le = %s, "
                           "statut = %s, soldee_le = %s WHERE id = %s",
                           (principal, courus, maintenant,
                            "remboursee" if solde else "en_cours",
                            maintenant if solde else None, av[0]))
        return {"montant": montant, "commission": commission, "prelevement": prelevement,
                "avance": av[0] if prelevement and av else None, "ecriture": r.ecriture_id}

    # -- Offrir et accorder une avance ------------------------------------------------------
    def historique(self, commercant_id: str) -> Historique:
        maintenant = self.horloge()
        with self.reserve.connection() as cx:
            t90, t30, actifs = cx.execute(
                "SELECT coalesce(sum(montant), 0), "
                "coalesce(sum(montant) FILTER (WHERE le > %(m)s - interval '30 days'), 0), "
                "count(DISTINCT (le AT TIME ZONE 'Africa/Dakar')::date) "
                "FROM encaissements WHERE commercant = %(c)s "
                "AND le > %(m)s - interval '90 days' AND le <= %(m)s",
                {"c": commercant_id, "m": maintenant}).fetchone()  # type: ignore[misc]
            premier = cx.execute("SELECT min(le) FROM encaissements WHERE commercant = %s",
                                 (commercant_id,)).fetchone()[0]  # type: ignore[index]
        anciennete = (maintenant - premier).days if premier else 0
        return Historique(int(t90), int(t30), int(actifs), anciennete)

    def offre(self, commercant_id: str) -> Offre:
        if self.avance_en_cours(commercant_id):
            return Offre(0, 0, Decimal(0), ("une avance est déjà en cours",))
        return calculer_offre(self.historique(commercant_id), self.regles)

    def accepter(self, commercant_id: str, montant: int) -> dict[str, Any]:
        """Le commerçant accepte tout ou partie de l'offre ; l'IMF verse."""
        o = self.offre(commercant_id)
        if not o.possible:
            raise OperationRefusee("avance_impossible", "Avance impossible : "
                                   + " ; ".join(o.raisons))
        if not self.regles.plancher <= montant <= o.montant:
            raise OperationRefusee("montant_hors_offre",
                                   f"Montant entre {self.regles.plancher} et {o.montant} F")
        commercant = self.pf.client(commercant_id)
        maintenant = self.horloge()
        aid = "AV-" + maintenant.strftime("%Y%m%d") + "-" + commercant_id[-6:]
        with self.reserve.connection() as cx, cx.transaction():
            try:
                r = self.livre.passer(f"avance:{aid}", f"Avance de l'IMF à {commercant.nom}", [
                    Ligne(self.compte_imf, debit=montant),
                    Ligne(commercant.compte, credit=montant)],
                    limites=self.pf.limites_avoirs(commercant))
            except SoldeInsuffisant:
                raise OperationRefusee("fonds_imf_insuffisants",
                                       "L'IMF n'a pas encore approvisionné ce produit") from None
            except PlafondDepasse:
                raise OperationRefusee("plafond_avoirs", "L'avance dépasserait le plafond "
                                       "des avoirs du portefeuille") from None
            cx.execute("INSERT INTO avances(id, commercant, montant, taux_annuel, taux, "
                       "principal, calcule_le, accordee_le, echeance, ecriture) "
                       "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                       "ON CONFLICT (id) DO NOTHING",
                       (aid, commercant_id, montant, self.regles.taux_annuel, o.taux, montant,
                        maintenant, maintenant,
                        maintenant.date() + timedelta(days=self.regles.duree_max),
                        r.ecriture_id))
        return {"avance": aid, "montant": montant, "taux_annuel": str(self.regles.taux_annuel),
                "taux": str(o.taux)}

    def avance_en_cours(self, commercant_id: str) -> dict[str, Any] | None:
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT id, montant, taux, principal, interets, echeance "
                               "FROM avances WHERE commercant = %s AND statut = 'en_cours'",
                               (commercant_id,)).fetchone()
        if ligne is None:
            return None
        return dict(zip(("id", "montant", "taux", "principal", "interets", "echeance"), ligne,
                        strict=True))

    def en_retard(self, jour: date) -> list[dict[str, Any]]:
        """Les avances non soldées à leur échéance : l'IMF et la conformité les revoient."""
        with self.reserve.connection() as cx:
            return [dict(zip(("id", "commercant", "principal", "echeance"), l, strict=True))
                    for l in cx.execute("SELECT id, commercant, principal, echeance FROM avances "
                                        "WHERE statut = 'en_cours' AND echeance < %s "
                                        "ORDER BY echeance", (jour,))]
