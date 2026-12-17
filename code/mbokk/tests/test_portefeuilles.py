from datetime import UTC, datetime, timedelta

import pytest
from psycopg_pool import ConnectionPool

from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles, normaliser_telephone
from mbokk.portefeuilles.service import lire_devis

SECRET = b"secret-de-test"


class Horloge:
    """Une horloge que le test peut avancer."""

    def __init__(self) -> None:
        self.maintenant = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.maintenant

    def avancer(self, **duree: float) -> None:
        self.maintenant += timedelta(**duree)


@pytest.fixture
def horloge() -> Horloge:
    return Horloge()


@pytest.fixture
def pf(reserve: ConnectionPool, horloge: Horloge) -> Portefeuilles:
    livre = GrandLivre(reserve)
    livre.ouvrir_compte("CANT-XOF", "Banque de cantonnement", "XOF", "actif")
    livre.ouvrir_compte("FRAIS-XOF", "Frais encaissés", "XOF", "produit")
    return Portefeuilles(reserve, livre, SECRET, horloge=horloge)


@pytest.fixture
def agent(pf: Portefeuilles) -> str:
    """Un agent du marché Castors, qui a acheté 5 millions de float."""
    a = pf.ouvrir("77 000 00 01", "Boutique Castors", agent=True)
    pf.livre.passer("float-1", "Achat de float", [
        Ligne("CANT-XOF", debit=5_000_000), Ligne(a.compte, credit=5_000_000)])
    return a.id


def test_telephone_normalise() -> None:
    assert normaliser_telephone("77 123 45 67") == "+221771234567"
    assert normaliser_telephone("00221 77-123-45-67") == "+221771234567"
    assert normaliser_telephone("+33 6 12 34 56 78") == "+33612345678"
    with pytest.raises(OperationRefusee):
        normaliser_telephone("12")


def test_ouverture_idempotente(pf: Portefeuilles) -> None:
    a = pf.ouvrir("771234567", "Awa Ndiaye")
    b = pf.ouvrir("+221 77 123 45 67", "Awa Ndiaye")
    assert a == b and a.niveau == 1 and pf.solde(a.id) == 0


def test_depot_puis_envoi(pf: Portefeuilles, agent: str) -> None:
    awa, modou = pf.ouvrir("771111111", "Awa Ndiaye"), pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 50_000, "dep-001")
    devis, jeton = pf.devis_envoi(awa.id, "772222222", 20_000)
    assert (devis.nom_masque, devis.frais, devis.total) == ("Modou D.", 0, 20_000)
    pf.envoyer(awa.id, jeton)
    assert (pf.solde(awa.id), pf.solde(modou.id)) == (30_000, 20_000)


def test_devis_rejoue_une_seule_fois(pf: Portefeuilles, agent: str) -> None:
    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 50_000, "dep-001")
    _, jeton = pf.devis_envoi(awa.id, "772222222", 20_000)
    assert pf.envoyer(awa.id, jeton) == pf.envoyer(awa.id, jeton)
    assert pf.solde(awa.id) == 30_000


def test_devis_modifie_ou_expire(pf: Portefeuilles, agent: str, horloge: Horloge) -> None:
    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 50_000, "dep-001")
    _, jeton = pf.devis_envoi(awa.id, "772222222", 20_000)
    corps, signature = jeton.split(".")
    with pytest.raises(OperationRefusee, match="invalide"):
        pf.envoyer(awa.id, corps[:-2] + "AA." + signature)
    horloge.avancer(minutes=6)
    with pytest.raises(OperationRefusee) as e:
        pf.envoyer(awa.id, jeton)
    assert e.value.code == "devis_expire"


def test_devis_d_un_autre_client(pf: Portefeuilles, agent: str) -> None:
    awa, modou = pf.ouvrir("771111111", "Awa Ndiaye"), pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 50_000, "dep-001")
    _, jeton = pf.devis_envoi(awa.id, "772222222", 20_000)
    assert lire_devis(jeton, SECRET).client == awa.id
    with pytest.raises(OperationRefusee, match="pas le vôtre"):
        pf.envoyer(modou.id, jeton)


def test_plafond_par_operation_et_sur_30_jours(pf: Portefeuilles, agent: str,
                                               horloge: Horloge) -> None:
    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 1_000_000, "dep-001")
    with pytest.raises(OperationRefusee) as e:
        pf.devis_envoi(awa.id, "772222222", 150_000)          # niveau 1 : 100 000 au plus
    assert e.value.code == "plafond_operation"
    for _ in range(3):
        pf.envoyer(awa.id, pf.devis_envoi(awa.id, "772222222", 100_000)[1])
    with pytest.raises(OperationRefusee) as e:                # 300 000 sur 30 jours
        pf.envoyer(awa.id, pf.devis_envoi(awa.id, "772222222", 1_000)[1])
    assert e.value.code == "plafond_30_jours"
    pf.changer(awa.id, auteur="conformite", niveau=2, motif="Pièce vérifiée")
    pf.envoyer(awa.id, pf.devis_envoi(awa.id, "772222222", 1_000)[1])


def test_plafond_des_avoirs(pf: Portefeuilles, agent: str) -> None:
    pf.ouvrir("771111111", "Awa Ndiaye")
    pf.deposer(agent, "771111111", 3_990_000, "dep-001")
    with pytest.raises(OperationRefusee) as e:
        pf.deposer(agent, "771111111", 20_000, "dep-002")
    assert e.value.code == "plafond_avoirs"


def test_seul_un_agent_depose(pf: Portefeuilles, agent: str) -> None:
    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.ouvrir("772222222", "Modou Diop")
    with pytest.raises(OperationRefusee) as e:
        pf.deposer(awa.id, "772222222", 1_000, "dep-001")
    assert e.value.code == "pas_agent"


def test_compte_suspendu(pf: Portefeuilles, agent: str) -> None:
    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 50_000, "dep-001")
    pf.changer(awa.id, auteur="conformite", statut="suspendu", motif="Vérification")
    with pytest.raises(OperationRefusee) as e:
        pf.devis_envoi(awa.id, "772222222", 1_000)
    assert e.value.code == "client_inactif" and "suspendu" not in e.value.message


def test_retrait_en_deux_temps(pf: Portefeuilles, agent: str) -> None:
    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.deposer(agent, "771111111", 50_000, "dep-001")
    demande = pf.demander_retrait(agent, "771111111", 30_000)
    assert pf.solde(awa.id) == 50_000                         # rien ne bouge avant confirmation
    eid = pf.confirmer_retrait(awa.id, demande.id)
    assert pf.confirmer_retrait(awa.id, demande.id) == eid    # confirmer deux fois : même écriture
    assert pf.solde(awa.id) == 20_000
    assert pf.solde(agent) == 5_000_000 - 50_000 + 30_000


def test_retrait_expire_ou_d_une_autre(pf: Portefeuilles, agent: str, horloge: Horloge) -> None:
    awa, modou = pf.ouvrir("771111111", "Awa Ndiaye"), pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 50_000, "dep-001")
    demande = pf.demander_retrait(agent, "771111111", 30_000)
    with pytest.raises(OperationRefusee, match="introuvable"):
        pf.confirmer_retrait(modou.id, demande.id)
    horloge.avancer(minutes=11)
    with pytest.raises(OperationRefusee, match="expirée"):
        pf.confirmer_retrait(awa.id, demande.id)
    assert pf.solde(awa.id) == 50_000


def test_journal_des_changements(pf: Portefeuilles, reserve: ConnectionPool) -> None:
    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.changer(awa.id, auteur="analyste-12", niveau=2, motif="Pièce et visage vérifiés")
    with reserve.connection() as cx:
        auteur, detail = cx.execute("SELECT auteur, detail FROM journal_clients "
                                    "WHERE client = %s", (awa.id,)).fetchone()  # type: ignore[misc]
    assert auteur == "analyste-12" and detail["niveau"] == 2


def test_plafond_tenu_sous_la_concurrence(pf: Portefeuilles, agent: str) -> None:
    """Dix envois simultanés de 50 000 F : le plafond de 300 000 F n'est jamais dépassé."""
    from concurrent.futures import ThreadPoolExecutor

    awa = pf.ouvrir("771111111", "Awa Ndiaye")
    pf.ouvrir("772222222", "Modou Diop")
    pf.deposer(agent, "771111111", 1_000_000, "dep-001")
    jetons = [pf.devis_envoi(awa.id, "772222222", 50_000)[1] for _ in range(10)]

    def envoyer(jeton: str) -> bool:
        try:
            pf.envoyer(awa.id, jeton)
            return True
        except OperationRefusee:
            return False

    with ThreadPoolExecutor(max_workers=10) as pool:
        assert sum(pool.map(envoyer, jetons)) == 6
    assert pf.solde(awa.id) == 700_000
