"""Interface publique du domaine canaux."""
from mbokk.canaux.client import ClientMbokk
from mbokk.canaux.ussd import LONGUEUR_MAX, TEXTES, MenuUssd

__all__ = ["LONGUEUR_MAX", "TEXTES", "ClientMbokk", "MenuUssd"]
