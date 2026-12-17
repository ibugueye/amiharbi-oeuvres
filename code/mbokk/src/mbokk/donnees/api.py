"""Interface publique du domaine des données (sans numpy ni pandas : la production
n'en a pas besoin ; le générateur et l'entraînement s'importent à part)."""
from mbokk.donnees.entrepot import consommateur_entrepot, pseudonyme
from mbokk.donnees.variables import SourceEntrepot

__all__ = ["SourceEntrepot", "consommateur_entrepot", "pseudonyme"]
