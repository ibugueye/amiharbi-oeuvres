"""Ce que les tests ordinaires ne voient pas : des demandes simultanées."""
from concurrent.futures import ThreadPoolExecutor

from mbokk.grand_livre.api import GrandLivre, Ligne, Resultat, SoldeInsuffisant


def crediter(livre: GrandLivre, compte: str, montant: int) -> None:
    livre.passer(f"init-{compte}", "Approvisionnement", [
        Ligne("CANT-XOF", debit=montant), Ligne(compte, credit=montant)])


def test_cinquante_envois_simultanes_sans_decouvert(livre: GrandLivre) -> None:
    crediter(livre, "W-AWA", 10_000)

    def envoyer(i: int) -> bool:
        try:
            livre.passer(f"e{i}", "Envoi", [Ligne("W-AWA", debit=1_000),
                                            Ligne("W-MODOU", credit=1_000)])
            return True
        except SoldeInsuffisant:
            return False

    with ThreadPoolExecutor(max_workers=16) as pool:
        reussis = sum(pool.map(envoyer, range(50)))
    assert reussis == 10
    assert livre.solde("W-AWA") == 0
    assert livre.solde("W-MODOU") == 10_000


def test_envois_croises_sans_interblocage(livre: GrandLivre) -> None:
    crediter(livre, "W-AWA", 1_000_000)
    crediter(livre, "W-MODOU", 1_000_000)

    def aller_retour(sens: int) -> None:
        de, vers = ("W-AWA", "W-MODOU") if sens == 0 else ("W-MODOU", "W-AWA")
        for i in range(100):
            livre.passer(f"{sens}-{i}", "Croisé", [Ligne(de, debit=10), Ligne(vers, credit=10)])

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(aller_retour, [0, 1]))          # une exception remonterait ici
    assert livre.solde("W-AWA") == livre.solde("W-MODOU") == 1_000_000


def test_meme_cle_dix_fois_en_meme_temps(livre: GrandLivre) -> None:
    crediter(livre, "W-AWA", 10_000)

    def payer(_: int) -> Resultat:
        return livre.passer("double-clic", "Envoi", [Ligne("W-AWA", debit=7_000),
                                                     Ligne("W-MODOU", credit=7_000)])

    with ThreadPoolExecutor(max_workers=10) as pool:
        resultats = list(pool.map(payer, range(10)))
    assert len({r.ecriture_id for r in resultats}) == 1
    assert sum(not r.rejouee for r in resultats) == 1
    assert livre.solde("W-AWA") == 3_000
