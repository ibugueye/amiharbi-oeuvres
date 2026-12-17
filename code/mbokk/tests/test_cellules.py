"""Chapitre 24 : profils de cellule et corridor entre deux cellules."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.cellules import PROFILS, verifier
from mbokk.corridor import ArriveeIndisponible, Corridor, Cote, convertir
from mbokk.grand_livre.api import GrandLivre, Ligne, PlafondDepasse
from mbokk.reglages import Reglages


def test_profils() -> None:
    assert verifier(PROFILS["SN"]) == [] and verifier(PROFILS["FR"]) == []
    # La cellule Cameroun n'est pas prête : pas de textes USSD en anglais, médiation à désigner.
    assert verifier(PROFILS["CM"]) == ["textes USSD absents pour la langue en",
                                      "mediation : à renseigner avant l'ouverture"]
    mauvais = replace(PROFILS["SN"], fuseau="Africa/Ngor", langues=("fr", "wo", "ff"),
                      rails=(("PISPI", "NOUVEAU-XOF"),))
    problemes = verifier(mauvais)
    assert "fuseau inconnu : Africa/Ngor" in problemes
    assert "textes USSD absents pour la langue ff" in problemes
    assert any("NOUVEAU-XOF sans poste comptable" in p for p in problemes)


def test_une_cellule_incomplete_ne_demarre_pas(reserve: ConnectionPool) -> None:
    with pytest.raises(RuntimeError, match="médiation|mediation"):
        with TestClient(creer_app(Reglages(url_base="x", zone="CM", devise="XAF"),
                                  reserve=reserve)):
            pass
    with pytest.raises(RuntimeError, match="XOF, pas en EUR"):
        creer_app(Reglages(url_base="x", zone="SN", devise="EUR"), reserve=reserve)


def test_conversions() -> None:
    assert convertir(10_000, "EUR", "XOF") == 65_595          # 100 € : 65 595,7 F
    assert convertir(65_596, "XOF", "EUR") == 10_000
    assert convertir(5_000, "XOF", "XAF") == 5_000
    with pytest.raises(ValueError):
        convertir(1, "EUR", "USD")


@pytest.fixture
def cellules(reserve: ConnectionPool) -> tuple[ConnectionPool, Cote, Cote]:
    paris, dakar = GrandLivre(reserve, fuseau="Europe/Paris"), GrandLivre(reserve)
    for code, devise, nature, client in [
            ("CANT-EUR", "EUR", "actif", False), ("FRAIS-EUR", "EUR", "produit", False),
            ("FX-EUR", "EUR", "actif", False), ("W-FATOU", "EUR", "passif", True),
            ("FX-XOF", "XOF", "actif", False), ("W-MERE", "XOF", "passif", True)]:
        (paris if devise == "EUR" else dakar).ouvrir_compte(code, code, devise, nature,
                                                            client=client)
    paris.passer("depot-fatou", "Virement SEPA", [Ligne("CANT-EUR", debit=50_000),
                                                   Ligne("W-FATOU", credit=50_000)])
    return reserve, Cote("Europe", paris, "EUR"), Cote("Sénégal", dakar, "XOF")


def test_envoi_entre_deux_cellules(cellules: tuple[ConnectionPool, Cote, Cote]) -> None:
    reserve, paris, dakar = cellules
    c = Corridor(reserve, paris, dakar)
    assert c.envoyer("K-1", "W-FATOU", 10_000, "W-MERE") == "credite"
    assert paris.livre.solde("W-FATOU") == 50_000 - 10_100        # 100 € + 1 € de frais
    assert dakar.livre.solde("W-MERE") == 65_595
    assert c.poursuivre("K-1") == "credite"                        # rejouer ne fait rien
    assert dakar.livre.solde("W-MERE") == 65_595
    assert -1 <= c.ecart_des_positions() <= 0                      # arrondi au franc près


def test_arrivee_injoignable_puis_reprise(cellules: tuple[ConnectionPool, Cote, Cote]) -> None:
    reserve, paris, dakar = cellules
    panne = {"active": True}

    def crediter(cle: str, lignes: list[Ligne]) -> None:
        if panne["active"]:
            raise ArriveeIndisponible
        dakar.livre.passer(cle, "Réception", lignes)

    c = Corridor(reserve, paris, dakar, crediter=crediter)
    assert c.envoyer("K-2", "W-FATOU", 5_000, "W-MERE") == "debite"
    assert dakar.livre.solde("W-MERE") == 0
    assert paris.livre.solde("W-FATOU") == 50_000 - 5_050         # jamais remboursé à l'aveugle
    panne["active"] = False
    assert c.poursuivre("K-2") == "credite"
    assert dakar.livre.solde("W-MERE") == convertir(5_000, "EUR", "XOF")


def test_refus_definitif_rembourse(cellules: tuple[ConnectionPool, Cote, Cote]) -> None:
    reserve, paris, dakar = cellules

    def crediter(cle: str, lignes: list[Ligne]) -> None:
        raise PlafondDepasse("plafond des avoirs de la bénéficiaire", "W-MERE", "solde_max")

    c = Corridor(reserve, paris, dakar, crediter=crediter)
    assert c.envoyer("K-3", "W-FATOU", 20_000, "W-MERE") == "rembourse"
    assert paris.livre.solde("W-FATOU") == 50_000                  # frais compris
    assert paris.livre.solde("FX-EUR") == 0 and c.ecart_des_positions() == 0
