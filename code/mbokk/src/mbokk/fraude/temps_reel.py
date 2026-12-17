"""Contrôle d'un envoi au moment où il est demandé (chapitre 17).

Quelques millisecondes, pas de modèle à charger : des règles simples sur des compteurs
déjà connus. Le score de risque du compte, calculé chaque nuit par les modèles, entre
comme une donnée parmi les autres. Trois issues : autoriser, demander une confirmation
supplémentaire, ou retenir l'envoi le temps qu'un analyste regarde."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Contexte:
    montant: int
    solde_avant: int
    destinataire_nouveau: bool          # jamais payé par ce compte
    envois_derniere_heure: int
    plus_gros_envoi_90j: int            # 0 pour un compte qui n'a jamais envoyé
    appareil_age_heures: float          # depuis l'enregistrement de l'appareil (chapitre 14)
    destinataire_signale: bool          # compte sous alerte ouverte ou déclaré
    heure: int                          # heure locale, 0 à 23
    risque_compte: float = 0.0          # score de la nuit, entre 0 et 1


@dataclass(frozen=True)
class Seuils:
    rafale: int = 5                     # envois en une heure
    multiple_habituel: float = 3.0
    part_du_solde: float = 0.8
    nuit: tuple[int, int] = (0, 5)      # de minuit à 5 h exclues
    appareil_recent_heures: float = 24 * 7
    risque_eleve: float = 0.9


@dataclass(frozen=True)
class Verdict:
    action: str                         # autoriser, confirmer, retenir
    raisons: list[str] = field(default_factory=list)


def controler_envoi(c: Contexte, s: Seuils | None = None) -> Verdict:
    s = s or Seuils()
    retenir: list[str] = []
    confirmer: list[str] = []
    if c.destinataire_signale:
        retenir.append("destinataire sous surveillance")
    if c.envois_derniere_heure >= s.rafale:
        retenir.append("rafale d'envois")
    inhabituel = c.montant > s.multiple_habituel * max(c.plus_gros_envoi_90j, 5_000)
    vide = c.solde_avant > 0 and c.montant >= s.part_du_solde * c.solde_avant
    if c.destinataire_nouveau and inhabituel and vide:
        # Le schéma de la prise de contrôle : tout part, d'un coup, vers un inconnu.
        (retenir if c.appareil_age_heures < s.appareil_recent_heures else confirmer).append(
            "montant inhabituel vers un nouveau destinataire")
    if c.destinataire_nouveau and inhabituel and s.nuit[0] <= c.heure < s.nuit[1]:
        confirmer.append("envoi inhabituel en pleine nuit")
    if c.risque_compte >= s.risque_eleve and c.destinataire_nouveau:
        confirmer.append("compte signalé par la surveillance de la nuit")
    if retenir:
        return Verdict("retenir", retenir + confirmer)
    if confirmer:
        return Verdict("confirmer", confirmer)
    return Verdict("autoriser")
