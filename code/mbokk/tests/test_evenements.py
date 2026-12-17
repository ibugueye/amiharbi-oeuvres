from datetime import date

import psycopg
import pytest
from psycopg_pool import ConnectionPool

from mbokk.donnees.entrepot import consommateur_entrepot, pseudonyme
from mbokk.evenements import Consommateur, Evenement, emettre
from mbokk.grand_livre.api import GrandLivre, Ligne, SoldeInsuffisant


def approvisionner(livre: GrandLivre, compte: str, montant: int, cle: str) -> None:
    livre.passer(cle, "Approvisionnement", [Ligne("CANT-XOF", debit=montant),
                                            Ligne(compte, credit=montant)])


def test_evenement_seulement_si_l_ecriture_existe(livre: GrandLivre,
                                                  reserve: ConnectionPool) -> None:
    approvisionner(livre, "W-AWA", 10_000, "depot:1")
    with pytest.raises(SoldeInsuffisant):
        livre.passer("envoi:1", "Envoi", [Ligne("W-AWA", debit=50_000),
                                          Ligne("W-MODOU", credit=50_000)])
    livre.passer("depot:1", "Approvisionnement", [Ligne("CANT-XOF", debit=10_000),
                                                  Ligne("W-AWA", credit=10_000)])  # rejouée
    with reserve.connection() as cx:
        assert cx.execute("SELECT count(*) FROM evenements").fetchone() == (1,)


def test_chaque_evenement_traite_une_fois(livre: GrandLivre, reserve: ConnectionPool) -> None:
    vus: list[int] = []
    c = Consommateur(reserve, "test", lambda cx, ev: vus.append(ev.id))
    for i in range(3):
        approvisionner(livre, "W-AWA", 1_000, f"depot:{i}")
    assert c.tourner() == 3
    approvisionner(livre, "W-AWA", 1_000, "depot:3")
    assert c.tourner() == 1 and c.tourner() == 0
    assert len(vus) == len(set(vus)) == 4


def test_transaction_longue_jamais_sautee(livre: GrandLivre, reserve: ConnectionPool) -> None:
    """Une transaction ouverte longtemps valide son événement APRÈS un plus récent."""
    vus: list[str] = []
    c = Consommateur(reserve, "test", lambda cx, ev: vus.append(ev.donnees["nom"]))
    longue = psycopg.connect(reserve.conninfo)
    longue.execute("BEGIN")
    emettre(longue, "essai", "essai", {"nom": "lent"})          # pas encore validé
    with reserve.connection() as cx:
        emettre(cx, "essai", "essai", {"nom": "rapide"})        # validé tout de suite
    c.tourner()
    assert vus == []                       # « rapide » attend : « lent » pourrait le précéder
    longue.commit()
    longue.close()
    c.tourner()
    assert vus == ["lent", "rapide"]       # l'ordre des transactions est respecté


def test_un_traitement_qui_echoue_ne_fait_pas_avancer(livre: GrandLivre,
                                                     reserve: ConnectionPool) -> None:
    def fragile(cx: psycopg.Connection, ev: Evenement) -> None:
        raise RuntimeError("panne du consommateur")

    approvisionner(livre, "W-AWA", 1_000, "depot:1")
    with pytest.raises(RuntimeError):
        Consommateur(reserve, "fragile", fragile).tourner()
    vus: list[int] = []
    assert Consommateur(reserve, "fragile", lambda cx, ev: vus.append(ev.id)).tourner() == 1


def test_entrepot_pseudonymise(livre: GrandLivre, reserve: ConnectionPool) -> None:
    approvisionner(livre, "W-AWA", 20_000, "depot:1")
    livre.passer("envoi:D-1", "Envoi à Modou D.", [Ligne("W-AWA", debit=5_000),
                                                    Ligne("W-MODOU", credit=5_000)])
    consommateur_entrepot(reserve, b"cle-pseudo").tourner()
    with reserve.connection() as cx:
        lignes = cx.execute("SELECT type, compte_pseudo, nature_compte, montant "
                            "FROM entrepot.operations ORDER BY ecriture, montant").fetchall()
        tout = str(cx.execute("SELECT * FROM entrepot.operations").fetchall())
    assert ("envoi", pseudonyme("W-AWA", b"cle-pseudo"), "portefeuille", -5_000) in lignes
    assert "W-AWA" not in tout and "Modou" not in tout
    with reserve.connection() as cx:
        par_jour = cx.execute("SELECT jour, type, sum(montant) FILTER (WHERE montant > 0) "
                              "FROM entrepot.operations WHERE nature_compte = 'portefeuille' "
                              "GROUP BY jour, type ORDER BY type").fetchall()
    assert [(t, int(m)) for _, t, m in par_jour] == [("depot", 20_000), ("envoi", 5_000)]
    assert all(isinstance(j, date) for j, _, _ in par_jour)
