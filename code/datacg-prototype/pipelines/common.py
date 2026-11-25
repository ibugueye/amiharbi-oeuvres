"""Utilitaires partagés par les quatre ateliers du prototype DataCG."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["figure.dpi"] = 130
plt.rcParams["font.size"] = 9
plt.rcParams["axes.facecolor"] = "white"
plt.rcParams["figure.facecolor"] = "white"


class ColonnesManquantes(Exception):
    """Levée quand un fichier importé ne correspond pas au schéma attendu par l'atelier."""

    def __init__(self, colonnes_manquantes, colonnes_attendues):
        self.colonnes_manquantes = colonnes_manquantes
        self.colonnes_attendues = colonnes_attendues
        message = (
            f"{len(colonnes_manquantes)} colonne(s) attendue(s) sont absentes du fichier importé : "
            f"{', '.join(colonnes_manquantes)}."
        )
        super().__init__(message)


def valider_colonnes(df, colonnes_requises):
    manquantes = [c for c in colonnes_requises if c not in df.columns]
    if manquantes:
        raise ColonnesManquantes(manquantes, colonnes_requises)
