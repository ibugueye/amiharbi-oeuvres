"""Le profil de chaque cellule : tout ce qui change d'une zone à l'autre (chapitre 24).

Ouvrir une cellule, c'est d'abord remplir un profil, puis le faire accepter par
`verifier`. L'application refuse de démarrer avec un profil incomplet : il vaut mieux
une cellule qui ne s'ouvre pas qu'une cellule ouverte à moitié."""
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class ProfilCellule:
    zone: str                     # SN, CM, FR
    pays: str
    devise: str
    indicatif: str
    fuseau: str
    langues: tuple[str, ...]      # langues de l'USSD et des SMS
    rails: tuple[tuple[str, str], ...]          # (rail, compte de règlement)
    regulateur: str
    renseignement_financier: str
    mediation: str
    plafond_avoirs: int | None    # par client, en unités de la devise ; None : pas de plafond
    pret: bool                    # le microcrédit est-il proposé dans la cellule ?

    def comptes_internes(self) -> list[tuple[str, str]]:
        d = self.devise
        base = [(f"CANT-{d}", "actif"), (f"FRAIS-{d}", "produit"), (f"TRANSIT-{d}", "passif"),
                (f"CARTES-ATTENTE-{d}", "passif"), (f"CARTES-{d}", "actif"),
                (f"CREANCES-CARTES-{d}", "actif"), (f"FX-{d}", "actif")]
        return base + [(compte, "actif") for _, compte in self.rails]


PROFILS: dict[str, ProfilCellule] = {
    "SN": ProfilCellule("SN", "Sénégal", "XOF", "221", "Africa/Dakar", ("fr", "wo"),
                        (("PISPI", "PISPI-XOF"),), "BCEAO et Commission bancaire de l'UMOA",
                        "CENTIF du Sénégal", "OQSF", 4_000_000, True),
    "CM": ProfilCellule("CM", "Cameroun", "XAF", "237", "Africa/Douala", ("fr", "en"),
                        (("GIMACPAY", "GIMAC-XAF"),), "BEAC et COBAC",
                        "ANIF du Cameroun", "à désigner avec la conformité", None, True),
    "FR": ProfilCellule("FR", "France", "EUR", "33", "Europe/Paris", ("fr",),
                        (("SEPA_INST", "SEPA-EUR"),), "ACPR",
                        "Tracfin", "médiateur désigné par le partenaire", None, False),
}


def verifier(p: ProfilCellule, langues_disponibles: set[str] | None = None) -> list[str]:
    """Ce qui manque ou ne va pas dans un profil. Liste vide : la cellule peut s'ouvrir."""
    from mbokk.backoffice.api import CompteSansPoste, poste
    from mbokk.canaux.api import TEXTES

    problemes = []
    if len(p.devise) != 3 or not p.devise.isupper():
        problemes.append(f"devise invalide : {p.devise}")
    if not p.indicatif.isdigit():
        problemes.append(f"indicatif invalide : {p.indicatif}")
    try:
        ZoneInfo(p.fuseau)
    except (ZoneInfoNotFoundError, ValueError):
        problemes.append(f"fuseau inconnu : {p.fuseau}")
    if not p.rails:
        problemes.append("aucun rail de paiement")
    for code, _ in p.comptes_internes():
        if not code.endswith(p.devise):
            problemes.append(f"compte {code} dans une autre devise que {p.devise}")
        try:
            poste(code)
        except CompteSansPoste:
            problemes.append(f"compte {code} sans poste comptable (chapitre 18)")
    disponibles = langues_disponibles if langues_disponibles is not None else set(TEXTES)
    for langue in p.langues:
        if langue not in disponibles:
            problemes.append(f"textes USSD absents pour la langue {langue}")
    for champ in ("regulateur", "renseignement_financier", "mediation"):
        if not getattr(p, champ).strip() or getattr(p, champ).startswith("à "):
            problemes.append(f"{champ} : à renseigner avant l'ouverture")
    return problemes


# -- Plusieurs pays dans une même cellule (chapitre 26) ----------------------------------
@dataclass(frozen=True)
class Pays:
    """Ce qui change d'un pays à l'autre à l'intérieur d'une même union monétaire.

    Même devise, même banque centrale, même rail : ces pays partagent la cellule de
    l'union, son grand livre et ses règles. Restent nationaux : l'indicatif, les langues,
    la cellule de renseignement financier, l'autorité de protection des données,
    l'autorisation d'exercer et les déclarations qui vont avec."""
    code: str
    nom: str
    cellule: str                  # la zone de la cellule qui l'héberge
    indicatif: str
    langues: tuple[str, ...]
    renseignement_financier: str
    protection_donnees: str
    autorisation: str             # sur quoi repose le droit d'exercer dans ce pays
    chiffres: int                 # longueur du numéro national, sans l'indicatif


PAYS: dict[str, Pays] = {
    "SN": Pays("SN", "Sénégal", "SN", "221", ("fr", "wo"), "CENTIF du Sénégal",
               "Commission de protection des données personnelles (CDP)",
               "agrément d'établissement de monnaie électronique (BCEAO)", 9),
    "CI": Pays("CI", "Côte d'Ivoire", "SN", "225", ("fr",), "CENTIF de Côte d'Ivoire",
               "ARTCI, autorité de protection des données",
               "autorisation de la BCEAO d'exercer dans un autre État de l'Union", 10),
}


def pays_du_telephone(telephone: str) -> Pays:
    """Le pays d'une cliente se lit dans l'indicatif de son numéro, au format +XXX…"""
    for p in PAYS.values():
        if telephone.startswith("+" + p.indicatif):
            return p
    raise ValueError(f"Aucun pays ouvert pour le numéro {telephone}")


def numero_invalide(telephone: str) -> str | None:
    """Un message pour la cliente si le numéro ne peut pas exister dans son pays."""
    p = pays_du_telephone(telephone)
    national = telephone[1 + len(p.indicatif):]
    if len(national) == p.chiffres:
        return None
    if p.code == "CI" and len(national) == 8:
        # Depuis le 31 janvier 2021, les numéros ivoiriens ont dix chiffres.
        return ("Ancien numéro ivoirien à 8 chiffres : ajoutez devant le préfixe de "
                "l'opérateur (01, 05 ou 07)")
    return f"Un numéro en +{p.indicatif} a {p.chiffres} chiffres après l'indicatif"


def verifier_pays(p: Pays, langues_disponibles: set[str] | None = None) -> list[str]:
    """Ce qui manque avant d'ouvrir un pays dans sa cellule. Liste vide : il peut ouvrir."""
    from mbokk.canaux.api import TEXTES

    problemes = []
    hote = PROFILS.get(p.cellule)
    if hote is None:
        problemes.append(f"cellule hôte inconnue : {p.cellule}")
    if not p.indicatif.isdigit():
        problemes.append(f"indicatif invalide : {p.indicatif}")
    disponibles = langues_disponibles if langues_disponibles is not None else set(TEXTES)
    for langue in p.langues:
        if langue not in disponibles:
            problemes.append(f"textes USSD absents pour la langue {langue}")
    for champ in ("renseignement_financier", "protection_donnees", "autorisation"):
        valeur = getattr(p, champ)
        if not valeur.strip() or valeur.startswith("à "):
            problemes.append(f"{champ} : à renseigner avant l'ouverture")
    autres = [q for q in PAYS.values() if q.code != p.code and q.indicatif == p.indicatif]
    if autres:
        problemes.append(f"indicatif {p.indicatif} déjà pris par {autres[0].nom}")
    return problemes
