"""Règles de la cellule : plafonds par niveau, plafond des avoirs, frais.

Les valeurs sont illustratives. Les vraies viennent de la politique de conformité
et de la grille tarifaire approuvées par la direction, dans le respect des textes."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_FLOOR, Decimal


@dataclass(frozen=True)
class Plafonds:
    par_operation: int      # F CFA
    par_30_jours: int       # total des sorties sur 30 jours glissants


PLAFONDS = {
    1: Plafonds(par_operation=100_000, par_30_jours=300_000),
    2: Plafonds(par_operation=500_000, par_30_jours=2_000_000),
    3: Plafonds(par_operation=2_000_000, par_30_jours=10_000_000),
}

# Instruction BCEAO n° 020 du 8 octobre 2026 : avoirs d'un client chez un émetteur.
PLAFOND_AVOIRS = 4_000_000


@dataclass(frozen=True)
class Grille:
    """Grille de frais d'une cellule, en vigueur à partir d'une date."""
    en_vigueur_le: date
    envoi_interne: Decimal          # taux sur le montant envoyé entre clients Mbokk
    depot: Decimal
    retrait: Decimal
    pispi_seuil_gratuit: int        # F CFA cumulés par jour (communiqué BCEAO du 2 oct. 2026)
    pispi_taux: Decimal             # au-delà du seuil ; 0,8 % au plus


# Les grilles ne se modifient jamais : on en ajoute une nouvelle, avec sa date.
GRILLES = [
    Grille(date(2026, 1, 1), Decimal("0"), Decimal("0"), Decimal("0"), 0, Decimal("0.005")),
    Grille(date(2026, 11, 2), Decimal("0"), Decimal("0"), Decimal("0"), 8_000, Decimal("0.005")),
]
TAUX_MAX_PISPI = Decimal("0.008")


def grille(jour: date) -> Grille:
    """La grille en vigueur à une date donnée."""
    valables = [g for g in GRILLES if g.en_vigueur_le <= jour]
    if not valables:
        raise ValueError(f"Aucune grille de frais en vigueur le {jour}")
    return max(valables, key=lambda g: g.en_vigueur_le)


def appliquer_taux(montant: int, taux: Decimal) -> int:
    """Frais en francs entiers, arrondis en faveur du client."""
    return int((Decimal(montant) * taux).to_integral_value(rounding=ROUND_FLOOR))


def frais_pispi(montant: int, cumul_du_jour: int, g: Grille) -> int:
    """Gratuit tant que le cumul du jour, envoi compris, reste sous le seuil."""
    if g.pispi_taux > TAUX_MAX_PISPI:
        raise ValueError("Taux PI-SPI supérieur au maximum réglementaire")
    if cumul_du_jour + montant <= g.pispi_seuil_gratuit:
        return 0
    return appliquer_taux(montant, g.pispi_taux)
