"""La clôture : du grand livre opérationnel aux totaux de la comptabilité générale.

La table de correspondance se définit avec l'expert-comptable, dans le plan comptable
de la société (SYSCOHADA révisé pour Mbokk SA). Les intitulés ci-dessous sont ceux des
postes ; les numéros de comptes sont à compléter avec lui. Comme le code, la table se
versionne et se teste : tout compte du grand livre doit y trouver sa place."""
import csv
import io
from dataclasses import dataclass
from datetime import date

from mbokk.grand_livre.api import GrandLivre

VERSION = "2027-01"
# Du préfixe le plus long au plus court : CARTES-ATTENTE- avant CARTES-.
CORRESPONDANCE: list[tuple[str, str]] = [
    ("CREANCES-CARTES-", "Créances sur la clientèle (cartes)"),
    ("CARTES-ATTENTE-", "Autorisations de paiement par carte en attente"),
    ("CARTES-", "Compte de règlement du réseau de cartes"),
    ("W-", "Clientèle : portefeuilles de monnaie électronique"),
    ("SEQ-", "Clientèle : séquestres des cercles de tontine"),
    ("TRANSIT-", "Paiements sortants en cours"),
    ("PISPI-", "Compte de règlement des systèmes de paiement"),
    ("GIMAC-", "Compte de règlement des systèmes de paiement"),
    ("SEPA-", "Compte de règlement des systèmes de paiement"),
    ("CANT-", "Banque : compte de cantonnement"),
    ("FX-", "Position de change"),
    ("FRAIS-", "Produits : commissions"),
]
POSTES_CLIENTELE = ("W-", "SEQ-")


class CompteSansPoste(Exception):
    pass


def poste(compte: str) -> str:
    for prefixe, intitule in CORRESPONDANCE:
        if compte.startswith(prefixe):
            return intitule
    raise CompteSansPoste(f"{compte} n'a pas de poste comptable : compléter la correspondance")


@dataclass(frozen=True)
class Total:
    devise: str
    poste: str
    debit: int
    credit: int


def totaux(livre: GrandLivre, jour: date) -> list[Total]:
    """Soldes arrêtés du jour, regroupés par poste et par devise, au débit ou au crédit."""
    cumul: dict[tuple[str, str], int] = {}
    for compte, (nature, devise, solde) in livre.soldes_arretes(jour).items():
        signe = 1 if nature == "actif" else -1          # débit positif, crédit négatif
        cle = (devise, poste(compte))
        cumul[cle] = cumul.get(cle, 0) + signe * solde
    return [Total(d, p, max(v, 0), max(-v, 0)) for (d, p), v in sorted(cumul.items()) if v]


def equilibre(t: list[Total]) -> dict[str, int]:
    """Écart débit - crédit par devise : il doit être nul partout."""
    ecart: dict[str, int] = {}
    for x in t:
        ecart[x.devise] = ecart.get(x.devise, 0) + x.debit - x.credit
    return ecart


def en_csv(t: list[Total], jour: date) -> str:
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";")
    w.writerow(["jour", "version_correspondance", "devise", "poste", "debit", "credit"])
    for x in t:
        w.writerow([jour.isoformat(), VERSION, x.devise, x.poste, x.debit, x.credit])
    return sortie.getvalue()


@dataclass(frozen=True)
class Couverture:
    devise: str
    encours_clientele: int          # ce que Mbokk doit à ses clientes
    cantonnement_livre: int         # ce que le grand livre dit détenir à la banque
    releve_banque: int              # ce que la banque dit détenir
    marge: int                      # relevé - encours : jamais négative

    @property
    def suffisante(self) -> bool:
        return self.marge >= 0


def couverture(livre: GrandLivre, jour: date, releves: dict[str, int]) -> list[Couverture]:
    """Les fonds de la clientèle sont-ils entièrement couverts à la banque ?"""
    encours: dict[str, int] = {}
    cant: dict[str, int] = {}
    for compte, (_, devise, solde) in livre.soldes_arretes(jour).items():
        if compte.startswith(POSTES_CLIENTELE):
            encours[devise] = encours.get(devise, 0) + solde
        elif compte.startswith("CANT-"):
            cant[devise] = cant.get(devise, 0) + solde
    return [Couverture(d, encours.get(d, 0), cant.get(d, 0), releves.get(d, 0),
                       releves.get(d, 0) - encours.get(d, 0))
            for d in sorted(set(encours) | set(cant) | set(releves))]
