"""Réglages lus dans l'environnement, jamais écrits dans le code."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Reglages:
    url_base: str
    zone: str = "SN"
    devise: str = "XOF"
    niveau_journal: str = "INFO"
    secret_devis: str = "developpement-seulement"   # remplacé en production par le coffre
    auth_simplifiee: bool = False   # en-tête X-Client accepté : tests et démonstration seulement
    cle_pseudo: str = "developpement-seulement"     # pseudonymisation de l'entrepôt (ch. 15)
    demo: bool = False              # routes /demo : poste de développement seulement

    @classmethod
    def depuis_environnement(cls) -> "Reglages":
        return cls(
            url_base=_secret("MBOKK_BASE"),
            zone=os.environ.get("MBOKK_ZONE", "SN"),
            devise=os.environ.get("MBOKK_DEVISE", "XOF"),
            niveau_journal=os.environ.get("MBOKK_JOURNAL", "INFO"),
            secret_devis=_secret("MBOKK_SECRET_DEVIS"),
            auth_simplifiee=os.environ.get("MBOKK_AUTH_SIMPLIFIEE") == "1",
            cle_pseudo=_secret("MBOKK_CLE_PSEUDO"),
            demo=os.environ.get("MBOKK_DEMO") == "1",
        )


def _exiger(nom: str) -> str:
    """Une valeur indispensable n'a pas de valeur par défaut."""
    try:
        return os.environ[nom]
    except KeyError:
        raise RuntimeError(f"La variable {nom} n'est pas définie (voir .env.exemple)") from None


def _secret(nom: str) -> str:
    """Un secret vient d'un fichier monté par le coffre (NOM_FICHIER), sinon de la variable.

    En production, le coffre de l'hébergeur écrit chaque secret dans un fichier lisible
    par l'application seule (chapitre 19). Une variable d'environnement se voit trop
    facilement : dans la liste des processus, dans un rapport d'erreur, dans un journal."""
    chemin = os.environ.get(f"{nom}_FICHIER")
    if chemin:
        with open(chemin, encoding="utf-8") as f:
            valeur = f.read().strip()
        if not valeur:
            raise RuntimeError(f"Le fichier de {nom} est vide")
        return valeur
    return _exiger(nom)
