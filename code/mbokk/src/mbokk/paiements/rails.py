"""Ce que Mbokk attend d'un rail de paiement, et des simulateurs pour travailler sans lui.

Les vrais rails ont chacun leurs spécifications (messages ISO 20022, certificats,
procédures d'homologation). Le connecteur de chaque rail traduit ces spécifications
vers l'interface ci-dessous, qui est la seule que connaît le reste de Mbokk."""
import json
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from enum import Enum
from typing import Protocol

from mbokk import jetons


class Statut(Enum):
    ACCEPTE = "accepte"        # les fonds sont crédités chez le bénéficiaire : irrévocable
    REFUSE = "refuse"          # le rail ou l'établissement du bénéficiaire a refusé
    EN_COURS = "en_cours"      # reçu par le rail, résultat pas encore connu
    INCONNU = "inconnu"        # le rail ne connaît pas cette référence


class DelaiDepasse(Exception):
    """Pas de réponse à temps. On ne sait PAS si l'ordre a été exécuté."""


class Correspondance(Enum):
    OUI = "oui"
    PROCHE = "proche"
    NON = "non"
    IMPOSSIBLE = "impossible"


@dataclass(frozen=True)
class Verification:
    correspondance: Correspondance
    nom_connu: str | None = None    # nom proposé par l'établissement du bénéficiaire, si proche


@dataclass(frozen=True)
class Ordre:
    reference: str             # notre identifiant de paiement : la clé d'idempotence du rail
    montant: int
    devise: str
    beneficiaire: str
    nom_beneficiaire: str


@dataclass(frozen=True)
class Reponse:
    statut: Statut
    reference_rail: str | None = None
    motif: str | None = None


class Rail(Protocol):
    nom: str
    devise: str

    def verifier_beneficiaire(self, beneficiaire: str, nom: str) -> Verification: ...
    def envoyer(self, ordre: Ordre) -> Reponse: ...
    def interroger(self, reference: str) -> Reponse: ...
    def verifier_notification(self, corps: bytes, signature: str) -> bool: ...


# -- Simulateur ------------------------------------------------------------------------

def _simplifier(nom: str) -> str:
    sans = "".join(c for c in unicodedata.normalize("NFD", nom)
                   if unicodedata.category(c) != "Mn")
    return " ".join(sorted(sans.upper().split()))


@dataclass
class SimulateurRail:
    """Un rail de paiement de laboratoire, au comportement réglable.

    comptes   : les bénéficiaires connus du rail (alias ou IBAN -> nom)
    scenarios : comportement forcé pour un bénéficiaire donné :
      "refus"         le rail refuse ;
      "delai"         pas de réponse, mais l'ordre est exécuté ;
      "delai_refus"   pas de réponse, et l'ordre est refusé ;
      "lent"          réponse « en cours », puis acceptation au deuxième interrogatoire.
    """
    nom: str
    devise: str
    secret: bytes
    comptes: dict[str, str] = field(default_factory=dict)
    scenarios: dict[str, str] = field(default_factory=dict)
    ordres: dict[str, tuple[Ordre, Statut]] = field(default_factory=dict)
    interrogations: dict[str, int] = field(default_factory=dict)
    appels_envoyer: int = 0

    def verifier_beneficiaire(self, beneficiaire: str, nom: str) -> Verification:
        connu = self.comptes.get(beneficiaire)
        if connu is None:
            return Verification(Correspondance.IMPOSSIBLE)
        ressemblance = SequenceMatcher(None, _simplifier(nom), _simplifier(connu)).ratio()
        if ressemblance == 1:
            return Verification(Correspondance.OUI)
        if ressemblance >= 0.8:
            return Verification(Correspondance.PROCHE, connu)
        return Verification(Correspondance.NON)

    def envoyer(self, ordre: Ordre) -> Reponse:
        self.appels_envoyer += 1
        if ordre.reference in self.ordres:                  # même référence : même résultat
            ancien, statut = self.ordres[ordre.reference]
            if ancien != ordre:
                return Reponse(Statut.REFUSE, motif="Référence déjà utilisée")
            return self._reponse(ordre.reference, statut)
        scenario = self.scenarios.get(ordre.beneficiaire, "")
        if ordre.beneficiaire not in self.comptes or scenario in ("refus", "delai_refus"):
            statut = Statut.REFUSE
        elif scenario == "lent":
            statut = Statut.EN_COURS
        else:
            statut = Statut.ACCEPTE
        self.ordres[ordre.reference] = (ordre, statut)
        if scenario.startswith("delai"):
            raise DelaiDepasse(f"{self.nom} : pas de réponse pour {ordre.reference}")
        return self._reponse(ordre.reference, statut)

    def interroger(self, reference: str) -> Reponse:
        if reference not in self.ordres:
            return Reponse(Statut.INCONNU)
        ordre, statut = self.ordres[reference]
        self.interrogations[reference] = self.interrogations.get(reference, 0) + 1
        if statut is Statut.EN_COURS and self.interrogations[reference] >= 2:
            statut = Statut.ACCEPTE
            self.ordres[reference] = (ordre, statut)
        return self._reponse(reference, statut)

    def _reponse(self, reference: str, statut: Statut) -> Reponse:
        motif = "Bénéficiaire refusé par son établissement" if statut is Statut.REFUSE else None
        return Reponse(statut, f"{self.nom}-{reference}", motif)

    def verifier_notification(self, corps: bytes, signature: str) -> bool:
        return jetons.verifier(corps, signature, self.secret)

    def releve(self) -> list[tuple[str, int]]:
        """Ce que le rail a réellement exécuté : la base du rapprochement."""
        return [(ref, o.montant) for ref, (o, s) in self.ordres.items() if s is Statut.ACCEPTE]

    def notification_entrante(self, reference: str, alias: str, montant: int,
                              expediteur: str) -> tuple[bytes, str]:
        """Un établissement tiers envoie des fonds à un client Mbokk."""
        corps = json.dumps({"reference": reference, "alias": alias, "montant": montant,
                            "devise": self.devise, "expediteur": expediteur}).encode()
        return corps, jetons.signature(corps, self.secret)


def simulateur_pispi(secret: bytes) -> SimulateurRail:
    """PI-SPI (UEMOA) : alias = numéro de téléphone, francs CFA de l'Ouest."""
    return SimulateurRail("PISPI", "XOF", secret)


def simulateur_gimacpay(secret: bytes) -> SimulateurRail:
    """GIMACPAY (CEMAC) : francs CFA de l'Afrique centrale."""
    return SimulateurRail("GIMACPAY", "XAF", secret)


def simulateur_sepa_instant(secret: bytes) -> SimulateurRail:
    """SEPA Instant (zone euro), par la banque partenaire : bénéficiaire = IBAN."""
    return SimulateurRail("SEPA_INST", "EUR", secret)
