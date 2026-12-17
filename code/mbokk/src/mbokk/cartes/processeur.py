"""Simulateur du processeur de cartes, et vérification du numéro par la formule de Luhn.

En production, le processeur est un prestataire certifié PCI DSS, choisi avec la
banque émettrice partenaire. Il détient les numéros de carte ; Mbokk n'en voit que
des jetons. Le simulateur reproduit ce partage des rôles."""
import secrets
from dataclasses import dataclass, field
from datetime import date


def luhn_valide(numero: str) -> bool:
    """Le dernier chiffre d'un numéro de carte est une clé de contrôle (formule de Luhn)."""
    if not numero.isdigit() or len(numero) < 12:
        return False
    total = 0
    for i, c in enumerate(reversed(numero)):
        d = int(c)
        if i % 2 == 1:            # un chiffre sur deux, en partant de la droite, est doublé
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def cle_luhn(debut: str) -> str:
    """Chiffre à ajouter à « debut » pour obtenir un numéro valide."""
    return next(str(c) for c in range(10) if luhn_valide(debut + str(c)))


@dataclass(frozen=True)
class CarteCreee:
    jeton: str
    derniers_chiffres: str
    expire_fin: date


@dataclass
class SimulateurProcesseur:
    """Le coffre des numéros reste ici. Mbokk ne reçoit que le jeton et quatre chiffres."""
    bin_test: str = "999901"                          # préfixe fictif, hors des plages réelles
    coffre: dict[str, str] = field(default_factory=dict)

    def creer_carte(self, aujourd_hui: date) -> CarteCreee:
        corps = self.bin_test + "".join(secrets.choice("0123456789") for _ in range(9))
        numero = corps + cle_luhn(corps)
        jeton = "tok_" + secrets.token_hex(12)
        self.coffre[jeton] = numero
        fin = date(aujourd_hui.year + 3, aujourd_hui.month, 28)
        return CarteCreee(jeton, numero[-4:], fin)

    def message_autorisation(self, jeton: str, montant: int, commercant: str,
                             mcc: str = "5411", pays: str = "SN", devise: str = "XOF",
                             montant_origine: int | None = None,
                             en_ligne: bool = False,
                             authentifie: bool = False) -> dict[str, object]:
        """Ce que le processeur envoie à Mbokk quand un commerçant demande une autorisation."""
        return {"id": "aut_" + secrets.token_hex(8), "jeton": jeton, "montant": montant,
                "montant_origine": montant_origine or montant, "devise_origine": devise,
                "commercant": commercant, "mcc": mcc, "pays": pays, "en_ligne": en_ligne,
                "authentifie": authentifie}
