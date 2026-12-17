"""Combien de clientes pour une expérience contrôlée ? (chapitre 23)

Comparer deux proportions : par exemple la part des cotisations payées à l'heure avec
deux formulations d'un rappel. On fixe à l'avance l'écart qu'on veut pouvoir détecter,
le risque de conclure à tort à une différence (alpha) et la probabilité de voir
l'écart s'il existe (puissance). Le calcul donne l'effectif de chaque groupe."""
from math import ceil, sqrt
from statistics import NormalDist


def taille_par_groupe(p1: float, p2: float, alpha: float = 0.05,
                      puissance: float = 0.8) -> int:
    """Approximation normale, test bilatéral."""
    if not (0 < p1 < 1 and 0 < p2 < 1) or p1 == p2:
        raise ValueError("deux proportions différentes, entre 0 et 1")
    z_a = NormalDist().inv_cdf(1 - alpha / 2)
    z_b = NormalDist().inv_cdf(puissance)
    p = (p1 + p2) / 2
    n = (z_a * sqrt(2 * p * (1 - p)) + z_b * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 \
        / (p1 - p2) ** 2
    return ceil(n)


def duree_jours(effectif_par_groupe: int, participantes_par_jour: float,
                groupes: int = 2) -> int:
    """Combien de jours faut-il pour réunir tout le monde ?"""
    return ceil(effectif_par_groupe * groupes / participantes_par_jour)
