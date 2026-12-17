"""La grille de score en production : un fichier JSON lisible, appliqué en Python pur.

Le service de crédit n'importe ni scikit-learn ni pandas. Il lit une grille validée,
additionne des points, et explique sa décision par les variables qui ont coûté le
plus de points. Une grille ressemble à ceci :

    {"version": "2027-06-a", "variables": [
        {"nom": "jours_rentree", "bornes": [12, 25, 41], "points": [-31, 2, 18, 35],
         "manquant": -20}, ...]}

La classe i va jusqu'à bornes[i] inclus ; la dernière classe n'a pas de borne."""
import math
from bisect import bisect_left
from dataclasses import dataclass
from typing import Any

LIBELLES = {
    "anciennete": "ancienneté chez Mbokk",
    "jours_rentree": "nombre de jours avec une rentrée d'argent",
    "rentrees_par_jour": "montant des rentrées",
    "irregularite": "irrégularité des rentrées",
    "envois": "nombre d'envois",
    "contacts": "nombre de contacts",
    "part_retiree": "part de l'argent retirée en espèces",
    "tontine_part_retard": "retards de cotisation à la tontine",
    "tontine_retard_max": "plus long retard de cotisation",
    "ratio_pret_rentrees": "montant demandé par rapport aux rentrées",
}


@dataclass(frozen=True)
class Resultat:
    score: int
    points: dict[str, int]
    raisons: list[str]            # les variables qui ont coûté le plus, en clair


class Grille:
    def __init__(self, definition: dict[str, Any]):
        self.version: str = definition["version"]
        self.base: int = definition.get("base", 0)
        self.variables: list[dict[str, Any]] = definition["variables"]
        for v in self.variables:
            if len(v["points"]) != len(v["bornes"]) + 1:
                raise ValueError(f"grille invalide pour {v['nom']}")

    def classe(self, v: dict[str, Any], x: float | None) -> int | None:
        if x is None or (isinstance(x, float) and math.isnan(x)):
            return None
        return bisect_left(v["bornes"], x)

    def noter(self, valeurs: dict[str, float | None], nb_raisons: int = 3) -> Resultat:
        points, manque = {}, {}
        for v in self.variables:
            c = self.classe(v, valeurs.get(v["nom"]))
            p = v["manquant"] if c is None else v["points"][c]
            points[v["nom"]] = p
            manque[v["nom"]] = max(v["points"] + [v["manquant"]]) - p
        ordre = sorted((n for n in manque if manque[n] > 0), key=lambda n: -manque[n])
        return Resultat(self.base + sum(points.values()), points,
                        [LIBELLES.get(n, n) for n in ordre[:nb_raisons]])

    def bornes_du_score(self) -> tuple[int, int]:
        bas = sum(min(v["points"] + [v["manquant"]]) for v in self.variables)
        haut = sum(max(v["points"] + [v["manquant"]]) for v in self.variables)
        return self.base + bas, self.base + haut
