"""Envoyer d'une cellule à une autre (chapitres 4 et 24).

Fatou envoie 100 € depuis Paris ; sa mère reçoit 65 595 F CFA à Kaolack. Chaque cellule
a son grand livre : l'opération est faite de deux écritures, liées par un identifiant.

1. Départ : le portefeuille de Fatou est débité ; la position de change de la cellule
   Europe est créditée. L'état passe à « débité ».
2. Arrivée : la position de change de la cellule Sénégal est débitée ; le portefeuille
   de la mère est crédité. L'état passe à « crédité ».
3. Si l'arrivée refuse DÉFINITIVEMENT (compte fermé, plafond d'avoirs), le départ
   rembourse. Si l'arrivée ne répond pas, on réessaie : jamais de remboursement sur
   un statut inconnu (chapitre 11).

Chaque écriture a une clé dérivée de l'identifiant commun : rejouer une étape après une
panne ne crée jamais de doublon. Entre deux vraies cellules, les étapes 2 et 3 passent
par la boîte d'envoi du chapitre 15 ; ici, l'appel est direct pour rester lisible."""
from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal

from psycopg_pool import ConnectionPool

from mbokk.grand_livre.api import EcritureRefusee, GrandLivre, Ligne, PlafondDepasse

EUR_XOF = Decimal("655.957")        # parité fixe ; le franc CFA de la CEMAC a la même


class ArriveeIndisponible(Exception):
    """La cellule d'arrivée n'a pas répondu : statut inconnu, on réessaiera."""


@dataclass(frozen=True)
class Cote:
    """Ce qu'une cellule expose au corridor."""
    nom: str
    livre: GrandLivre
    devise: str

    @property
    def position(self) -> str:
        return f"FX-{self.devise}"

    @property
    def frais(self) -> str:
        return f"FRAIS-{self.devise}"


def convertir(montant: int, de: str, vers: str) -> int:
    """Centimes d'euro vers francs CFA, ou l'inverse, arrondi en faveur de la cliente
    qui reçoit au franc inférieur près ; entre deux francs CFA, à parité."""
    if de == vers or {de, vers} == {"XOF", "XAF"}:
        return montant
    if (de, vers) in (("EUR", "XOF"), ("EUR", "XAF")):
        return int((Decimal(montant) / 100 * EUR_XOF).to_integral_value(ROUND_FLOOR))
    if (de, vers) in (("XOF", "EUR"), ("XAF", "EUR")):
        return int((Decimal(montant) * 100 / EUR_XOF).to_integral_value(ROUND_FLOOR))
    raise ValueError(f"conversion {de} -> {vers} non prise en charge")


class Corridor:
    def __init__(self, reserve_depart: ConnectionPool, depart: Cote, arrivee: Cote,
                 taux_frais: Decimal = Decimal("0.01"),
                 crediter: Callable[[str, list[Ligne]], None] | None = None):
        self.reserve, self.depart, self.arrivee = reserve_depart, depart, arrivee
        self.taux = taux_frais
        # Par défaut, écriture directe dans le grand livre d'arrivée. Entre deux vraies
        # cellules : un appel réseau, qui peut lever ArriveeIndisponible.
        self._crediter = crediter or (lambda cle, lignes: self._ecrire_arrivee(cle, lignes))

    def _ecrire_arrivee(self, cle: str, lignes: list[Ligne]) -> None:
        self.arrivee.livre.passer(cle, "Réception depuis une autre cellule", lignes)

    def envoyer(self, oid: str, compte_client: str, montant: int, beneficiaire: str) -> str:
        """Débite au départ (étape 1), puis tente l'arrivée (étape 2). Renvoie l'état."""
        frais = int((Decimal(montant) * self.taux).to_integral_value(ROUND_FLOOR))
        recu = convertir(montant, self.depart.devise, self.arrivee.devise)
        self.depart.livre.passer(f"corridor:{oid}:depart", f"Envoi vers {self.arrivee.nom}", [
            Ligne(compte_client, debit=montant + frais), Ligne(self.depart.frais, credit=frais),
            Ligne(self.depart.position, credit=montant)])
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO corridors(id, cellule_arrivee, client, beneficiaire, "
                       "montant_depart, frais, montant_arrivee) VALUES (%s, %s, %s, %s, %s, "
                       "%s, %s) ON CONFLICT (id) DO NOTHING",
                       (oid, self.arrivee.nom, compte_client, beneficiaire, montant, frais, recu))
        return self.poursuivre(oid)

    def poursuivre(self, oid: str) -> str:
        """Étapes 2 et 3. Sans danger à rejouer : chaque écriture a sa clé."""
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT etat, client, beneficiaire, montant_depart, frais, "
                               "montant_arrivee FROM corridors WHERE id = %s",
                               (oid,)).fetchone()
        if ligne is None:
            raise ValueError(f"corridor {oid} inconnu")
        etat, client, benef, montant, frais, recu = ligne
        if etat != "debite":
            return str(etat)
        try:
            self._crediter(f"corridor:{oid}:arrivee", [
                Ligne(self.arrivee.position, debit=recu), Ligne(benef, credit=recu)])
        except ArriveeIndisponible:
            self._noter(oid, "debite", "arrivée injoignable : à réessayer")
            return "debite"
        except (PlafondDepasse, EcritureRefusee) as e:
            # Refus définitif : on rend tout, frais compris, à la cliente de départ.
            self.depart.livre.passer(f"corridor:{oid}:retour", "Envoi refusé à l'arrivée", [
                Ligne(self.depart.position, debit=montant), Ligne(self.depart.frais, debit=frais),
                Ligne(client, credit=montant + frais)])
            self._noter(oid, "rembourse", str(e))
            return "rembourse"
        self._noter(oid, "credite", None)
        return "credite"

    def _noter(self, oid: str, etat: str, motif: str | None) -> None:
        with self.reserve.connection() as cx:
            cx.execute("UPDATE corridors SET etat = %s, motif = %s, tentatives = tentatives + 1, "
                       "maj_le = now() WHERE id = %s AND etat = 'debite'", (etat, motif, oid))

    def ecart_des_positions(self) -> int:
        """Les deux positions de change doivent se compenser, à l'arrondi près. Renvoie
        l'écart en unités de la devise d'arrivée (positif : l'arrivée a trop versé)."""
        dep = self.depart.livre.solde(self.depart.position)
        arr = self.arrivee.livre.solde(self.arrivee.position)
        # Position de départ créditée (solde négatif d'un actif) ; d'arrivée débitée.
        return arr - convertir(-dep, self.depart.devise, self.arrivee.devise)
