"""Des indicateurs aux alertes (chapitre 20).

Une alerte n'existe que si quelqu'un doit agir, et elle dit quoi faire : chaque règle
porte le nom de sa fiche de réponse. « page » réveille l'astreinte ; « ticket » attend
les heures ouvrées."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Regle:
    nom: str
    indicateur: str
    seuil: float
    niveau: str            # page ou ticket
    fiche: str             # docs/exploitation/fiches/<fiche>.md
    sens: str = ">"        # > : alerte au-dessus du seuil ; < : en dessous


REGLES = [
    Regle("sorties_suspendues", "sorties_suspendues", 0, "page", "rapprochement"),
    Regle("transaction_trop_longue", "base_plus_ancienne_transaction_secondes", 60, "page",
          "transaction-longue"),
    Regle("paiements_inconnus", "paiements_a_examiner_total", 0, "ticket", "statut-inconnu"),
    Regle("entrepot_en_retard", 'evenements_retard_secondes{consommateur="entrepot"}', 900,
          "ticket", "consommateur-bloque"),
    Regle("restitutions_en_hausse", "restitutions_pour_mille_envois_7j", 2.0, "ticket",
          "restitutions"),
    Regle("entrepot_type_inconnu", "entrepot_part_type_autre_7j", 0.01, "ticket",
          "type-autre"),
]


@dataclass(frozen=True)
class Declenchement:
    regle: Regle
    valeur: float


def evaluer(valeurs: dict[str, float], regles: list[Regle] = REGLES) -> list[Declenchement]:
    """Un indicateur absent ne déclenche rien ici ; l'absence de données est surveillée à part."""
    sortie = []
    for r in regles:
        v = valeurs.get(r.indicateur)
        if v is None:
            continue
        if (r.sens == ">" and v > r.seuil) or (r.sens == "<" and v < r.seuil):
            sortie.append(Declenchement(r, v))
    return sorted(sortie, key=lambda d: d.regle.niveau != "page")
