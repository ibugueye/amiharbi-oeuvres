"""Qui a le droit de faire quoi dans les outils internes.

Le principe du moindre privilège : chaque rôle reçoit ce dont son travail a besoin,
rien de plus. Les plafonds de geste commercial sont des montants en francs CFA."""
from dataclasses import dataclass

from mbokk.portefeuilles.api import OperationRefusee

PERMISSIONS: dict[str, frozenset[str]] = {
    "conseiller": frozenset({"consulter_client", "suspendre", "geste", "ouvrir_restitution",
                             "traiter_reclamation"}),
    "superviseur": frozenset({"consulter_client", "suspendre", "reactiver", "geste",
                              "ouvrir_restitution", "valider", "escalader_restitution",
                              "traiter_reclamation"}),
    "finance": frozenset({"cloture", "couverture"}),
    "conformite": frozenset({"consulter_client", "voir_identite", "suspendre", "reactiver",
                             "fermer", "calendrier", "statistiques_reclamations"}),
    "auditeur": frozenset({"lire_journal"}),
}
# Au-delà, le geste attend la validation d'une seconde personne.
PLAFONDS_GESTE = {"conseiller": 2_000, "superviseur": 20_000}


@dataclass(frozen=True)
class Operateur:
    id: str
    nom: str
    role: str
    actif: bool = True

    def exiger(self, permission: str) -> None:
        if not self.actif or permission not in PERMISSIONS.get(self.role, frozenset()):
            raise OperationRefusee("interdit", f"Action « {permission} » non autorisée "
                                   f"pour le rôle {self.role}.")
