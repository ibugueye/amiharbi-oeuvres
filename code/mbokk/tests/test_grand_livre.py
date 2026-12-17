from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest
from psycopg_pool import ConnectionPool

from mbokk.grand_livre.api import (
    CleDejaUtilisee,
    CompteInconnu,
    EcritureRefusee,
    GrandLivre,
    Ligne,
    SoldeInsuffisant,
)


def float_agent(livre: GrandLivre, montant: int, cle: str) -> None:
    """L'agent dépose des espèces à la banque de cantonnement et reçoit du float."""
    livre.passer(cle, "Achat de float", [
        Ligne("CANT-XOF", debit=montant), Ligne("W-AGENT-CASTORS", credit=montant)])


def depot(livre: GrandLivre, compte: str, montant: int, cle: str) -> int:
    """Dépôt d'espèces chez un agent : le float de l'agent baisse, le portefeuille monte."""
    if livre.solde("W-AGENT-CASTORS") < montant:
        float_agent(livre, 1_000_000, "float-" + cle)
    return livre.passer(cle, "Dépôt chez un agent", [
        Ligne("W-" + compte, credit=montant), Ligne("W-AGENT-CASTORS", debit=montant)]).ecriture_id


def envoi(livre: GrandLivre, de: str, vers: str, montant: int, frais: int, cle: str) -> int:
    lignes = [Ligne(f"W-{de}", debit=montant + frais), Ligne(f"W-{vers}", credit=montant)]
    if frais:
        lignes.append(Ligne("FRAIS-XOF", credit=frais))
    return livre.passer(cle, f"Envoi {de} vers {vers}", lignes).ecriture_id


# -- Règles de base -------------------------------------------------------------

def test_depot_puis_envoi(livre: GrandLivre) -> None:
    depot(livre, "AWA", 20_000, "d1")
    envoi(livre, "AWA", "MODOU", 10_000, 100, "e1")
    assert livre.solde("W-AWA") == 9_900
    assert livre.solde("W-MODOU") == 10_000
    assert livre.solde("FRAIS-XOF") == 100
    assert livre.solde("W-AGENT-CASTORS") == 980_000
    assert livre.solde("CANT-XOF") == 1_000_000      # tout l'argent des clients est cantonné
    assert livre.balance() == {"XOF": (1_030_100, 1_030_100)}


def test_solde_insuffisant_ne_laisse_aucune_trace(livre: GrandLivre) -> None:
    depot(livre, "AWA", 5_000, "d1")
    with pytest.raises(SoldeInsuffisant):
        envoi(livre, "AWA", "MODOU", 10_000, 0, "e1")
    assert livre.solde("W-MODOU") == 0
    assert livre.releve("W-MODOU") == []


@pytest.mark.parametrize("lignes, message", [
    ([Ligne("W-AWA", credit=10)], "au moins deux"),
    ([Ligne("W-AWA", credit=10, debit=10), Ligne("CANT-XOF", debit=10)], "pas les deux"),
    ([Ligne("W-AWA", credit=-5), Ligne("CANT-XOF", debit=-5)], "pas les deux"),
])
def test_formes_refusees(livre: GrandLivre, lignes: list[Ligne], message: str) -> None:
    with pytest.raises(EcritureRefusee, match=message):
        livre.passer("x", "invalide", lignes)


def test_desequilibre_refuse_par_la_base(livre: GrandLivre) -> None:
    with pytest.raises(psycopg.errors.RaiseException, match="déséquilibrée"):
        livre.passer("x", "faux", [Ligne("W-AWA", credit=1_000), Ligne("CANT-XOF", debit=999)])
    assert livre.balance() == {}


def test_compte_inconnu(livre: GrandLivre) -> None:
    with pytest.raises(CompteInconnu, match="W-PERSONNE"):
        livre.passer("x", "?", [Ligne("W-PERSONNE", credit=1), Ligne("CANT-XOF", debit=1)])


def test_devises_equilibrees_separement(livre: GrandLivre) -> None:
    livre.ouvrir_compte("FX-XOF", "Change XOF", "XOF", "actif")
    livre.ouvrir_compte("FX-EUR", "Change EUR", "EUR", "actif")
    livre.ouvrir_compte("W-AWA-EUR", "Awa en euros", "EUR", "passif", client=True)
    depot(livre, "AWA", 65_596, "d1")
    # 65 596 F = 100,00 € : chaque devise s'équilibre de son côté.
    livre.passer("c1", "Conversion", [
        Ligne("W-AWA", debit=65_596), Ligne("FX-XOF", credit=65_596),
        Ligne("FX-EUR", debit=10_000), Ligne("W-AWA-EUR", credit=10_000)])
    assert livre.solde("W-AWA-EUR") == 10_000
    with pytest.raises(psycopg.errors.RaiseException, match="déséquilibrée"):
        livre.passer("c2", "Conversion fausse", [
            Ligne("FX-XOF", debit=10_000), Ligne("W-AWA-EUR", credit=10_000)])


# -- Idempotence -------------------------------------------------------------------

def test_meme_demande_meme_resultat(livre: GrandLivre) -> None:
    depot(livre, "AWA", 20_000, "d1")
    premier = livre.passer("e1", "Envoi", [Ligne("W-AWA", debit=5_000),
                                           Ligne("W-MODOU", credit=5_000)])
    # Même contenu, lignes dans un autre ordre : c'est la même demande.
    second = livre.passer("e1", "Envoi", [Ligne("W-MODOU", credit=5_000),
                                          Ligne("W-AWA", debit=5_000)])
    assert (second.ecriture_id, second.rejouee) == (premier.ecriture_id, True)
    assert livre.solde("W-AWA") == 15_000


def test_cle_reutilisee_pour_autre_chose(livre: GrandLivre) -> None:
    depot(livre, "AWA", 20_000, "d1")
    with pytest.raises(CleDejaUtilisee):
        livre.passer("d1", "Dépôt chez un agent", [
            Ligne("W-AWA", credit=99_000), Ligne("W-AGENT-CASTORS", debit=99_000)])


# -- Immuabilité et droits ------------------------------------------------------------

def test_rien_ne_se_modifie(livre: GrandLivre, reserve: ConnectionPool) -> None:
    depot(livre, "AWA", 20_000, "d1")
    with reserve.connection() as cx:
        for ordre in ("UPDATE lignes SET credit = 1", "DELETE FROM lignes",
                      "DELETE FROM ecritures", "TRUNCATE lignes CASCADE",
                      "UPDATE comptes SET nature = 'actif' WHERE code = 'W-AWA'"):
            with pytest.raises(psycopg.errors.RaiseException):
                cx.execute(ordre)


def test_role_ecriture_ne_peut_que_ajouter(livre: GrandLivre, reserve: ConnectionPool) -> None:
    depot(livre, "AWA", 20_000, "d1")
    with reserve.connection() as cx:
        cx.autocommit = False
        cx.execute("SET ROLE grand_livre_ecriture")
        assert cx.execute("SELECT count(*) FROM lignes").fetchone() == (4,)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cx.execute("UPDATE lignes SET credit = 1")
        cx.rollback()
        cx.execute("SET ROLE grand_livre_lecture")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cx.execute("INSERT INTO ecritures(cle, empreinte, libelle) VALUES ('a', 'b', 'c')")
        cx.rollback()
        cx.autocommit = True


# -- Annulation et fermeture ------------------------------------------------------------

def test_annulation(livre: GrandLivre) -> None:
    depot(livre, "AWA", 20_000, "d1")
    eid = envoi(livre, "AWA", "MODOU", 10_000, 100, "e1")
    livre.annuler(eid, "a1")
    soldes = [livre.solde(c) for c in ("W-AWA", "W-MODOU", "FRAIS-XOF")]
    assert soldes == [20_000, 0, 0]
    with pytest.raises(EcritureRefusee, match="déjà annulée"):
        livre.annuler(eid, "a2")


def test_annulation_impossible_si_destinataire_a_depense(livre: GrandLivre) -> None:
    depot(livre, "AWA", 20_000, "d1")
    eid = envoi(livre, "AWA", "MODOU", 10_000, 0, "e1")
    envoi(livre, "MODOU", "AWA", 8_000, 0, "e2")
    with pytest.raises(SoldeInsuffisant):
        livre.annuler(eid, "a1")


def test_fermeture(livre: GrandLivre) -> None:
    depot(livre, "AWA", 1_000, "d1")
    with pytest.raises(EcritureRefusee, match="à zéro"):
        livre.fermer_compte("W-AWA")
    livre.fermer_compte("W-MODOU")
    with pytest.raises(EcritureRefusee, match="fermé"):
        envoi(livre, "AWA", "MODOU", 500, 0, "e1")


# -- Soldes arrêtés ------------------------------------------------------------------------

def vieillir(reserve: ConnectionPool, jours: int) -> None:
    """Recule toutes les dates de « jours » jours, pour simuler le passage du temps.
    Les déclencheurs d'immuabilité sont suspendus le temps de l'opération : c'est un
    outil de test, que le rôle de l'application ne pourrait jamais exécuter."""
    with reserve.connection() as cx, cx.transaction():
        cx.execute("SET LOCAL session_replication_role = replica")
        for table in ("ecritures", "lignes"):
            cx.execute(f"UPDATE {table} SET horodatage = horodatage - %s",  # noqa: S608
                       (timedelta(days=jours),))


def test_solde_arrete_puis_lignes_du_jour(livre: GrandLivre, reserve: ConnectionPool) -> None:
    depot(livre, "AWA", 20_000, "d1")
    envoi(livre, "AWA", "MODOU", 5_000, 50, "e1")
    vieillir(reserve, 2)
    hier = date.today() - timedelta(days=1)
    assert livre.arreter(hier) == 5            # un solde arrêté par compte
    envoi(livre, "AWA", "MODOU", 1_000, 0, "e2")      # aujourd'hui
    assert livre.solde("W-AWA") == livre.solde_recalcule("W-AWA") == 13_950
    assert livre.verifier_arretes() == []


def test_arrete_refuse_avant_la_marge(livre: GrandLivre) -> None:
    hier = date.today() - timedelta(days=1)
    minuit = datetime.combine(date.today(), datetime.min.time(), UTC)
    with pytest.raises(EcritureRefusee, match="Trop tôt"):
        livre.arreter(hier, maintenant=minuit + timedelta(minutes=5))


def test_arrete_falsifie_detecte(livre: GrandLivre, reserve: ConnectionPool) -> None:
    depot(livre, "AWA", 20_000, "d1")
    vieillir(reserve, 2)
    livre.arreter(date.today() - timedelta(days=1))
    with reserve.connection() as cx, cx.transaction():
        cx.execute("SET LOCAL session_replication_role = replica")
        cx.execute("UPDATE soldes_arretes SET credits = credits + 1000000 WHERE compte = 'W-AWA'")
    assert len(livre.verifier_arretes()) == 1


# -- Relevé -------------------------------------------------------------------------------

def test_releve_pagine(livre: GrandLivre) -> None:
    depot(livre, "AWA", 10_000, "d1")
    for i in range(5):
        envoi(livre, "AWA", "MODOU", 1_000, 0, f"e{i}")
    page1 = livre.releve("W-AWA", limite=4)
    assert [m["solde_apres"] for m in page1] == [5_000, 6_000, 7_000, 8_000]
    page2 = livre.releve("W-AWA", limite=4, avant=int(page1[-1]["ligne"]))  # type: ignore[call-overload]
    assert [m["mouvement"] for m in page2] == [-1_000, 10_000]
