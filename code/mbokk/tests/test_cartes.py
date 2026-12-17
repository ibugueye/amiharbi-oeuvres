from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from psycopg_pool import ConnectionPool

from mbokk.cartes.api import Cartes, SimulateurProcesseur, luhn_valide
from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles


class Horloge:
    def __init__(self) -> None:
        self.maintenant = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.maintenant

    def avancer(self, **duree: float) -> None:
        self.maintenant += timedelta(**duree)


@pytest.fixture
def horloge() -> Horloge:
    return Horloge()


@pytest.fixture
def proc() -> SimulateurProcesseur:
    return SimulateurProcesseur()


@pytest.fixture
def cartes(reserve: ConnectionPool, horloge: Horloge, proc: SimulateurProcesseur) -> Cartes:
    livre = GrandLivre(reserve)
    for code, nature in [("CANT-XOF", "actif"), ("FRAIS-XOF", "produit"),
                         ("CARTES-ATTENTE-XOF", "passif"), ("CARTES-XOF", "actif"),
                         ("CREANCES-CARTES-XOF", "actif")]:
        livre.ouvrir_compte(code, code, "XOF", nature)
    pf = Portefeuilles(reserve, livre, b"devis", horloge=horloge)
    return Cartes(reserve, livre, pf, proc, horloge=horloge)


@pytest.fixture
def awa(cartes: Cartes) -> str:
    c = cartes.pf.ouvrir("771111111", "Awa Ndiaye")
    cartes.pf.changer(c.id, auteur="test", niveau=2)
    cartes.livre.passer("init", "Approvisionnement", [Ligne("CANT-XOF", debit=100_000),
                                                      Ligne(c.compte, credit=100_000)])
    return c.id


def test_luhn() -> None:
    assert luhn_valide("4111111111111111")
    assert not luhn_valide("4111111111111112")


def test_emission_sans_numero_chez_mbokk(cartes: Cartes, awa: str,
                                         proc: SimulateurProcesseur,
                                         reserve: ConnectionPool) -> None:
    carte = cartes.emettre(awa)
    numero = proc.coffre[carte.jeton]
    assert luhn_valide(numero) and numero.endswith(carte.derniers_chiffres)
    with reserve.connection() as cx:
        tout = str(cx.execute("SELECT * FROM cartes").fetchall())
    assert numero not in tout                      # le numéro complet n'est nulle part chez Mbokk


def test_niveau_1_sans_carte(cartes: Cartes) -> None:
    modou = cartes.pf.ouvrir("772222222", "Modou Diop")
    with pytest.raises(OperationRefusee, match="niveau 2"):
        cartes.emettre(modou.id)


def test_achat_bloque_puis_compense(cartes: Cartes, awa: str, proc: SimulateurProcesseur) -> None:
    carte = cartes.emettre(awa)
    m = proc.message_autorisation(carte.jeton, 15_000, "Auchan Mermoz")
    assert cartes.autoriser(m).approuvee
    assert cartes.autoriser(m).approuvee                       # même message : même décision
    assert cartes.pf.solde(awa) == 85_000                      # bloqué, pas encore payé
    assert cartes.livre.solde("CARTES-ATTENTE-XOF") == 15_000
    cartes.compenser(m["id"], 15_000)
    cartes.compenser(m["id"], 15_000)                          # présentation répétée
    assert cartes.pf.solde(awa) == 85_000
    assert cartes.livre.solde("CARTES-ATTENTE-XOF") == 0
    assert cartes.livre.solde("CARTES-XOF") == -15_000         # dû au réseau de cartes


def test_compensation_inferieure_rend_la_difference(cartes: Cartes, awa: str,
                                                    proc: SimulateurProcesseur) -> None:
    carte = cartes.emettre(awa)
    m = proc.message_autorisation(carte.jeton, 30_000, "Station Total", mcc="5542")
    cartes.autoriser(m)
    cartes.compenser(m["id"], 18_500)                          # le plein a coûté moins
    assert cartes.pf.solde(awa) == 100_000 - 18_500


def test_refus_avec_motif(cartes: Cartes, awa: str, proc: SimulateurProcesseur) -> None:
    carte = cartes.emettre(awa)
    cas = [
        (proc.message_autorisation(carte.jeton, 150_000, "Boutique"), "solde_insuffisant"),
        (proc.message_autorisation(carte.jeton, 1_000, "Casino", mcc="7995"),
         "categorie_interdite"),
        (proc.message_autorisation(carte.jeton, 1_000, "Site", en_ligne=True),
         "authentification_requise"),
        (proc.message_autorisation(carte.jeton, 1_000, "Zara", pays="FR"), "etranger_desactive"),
    ]
    for message, motif in cas:
        assert cartes.autoriser(message).motif == motif
    assert cartes.pf.solde(awa) == 100_000


def test_blocage_par_la_cliente(cartes: Cartes, awa: str, proc: SimulateurProcesseur) -> None:
    carte = cartes.emettre(awa)
    cartes.regler(awa, carte.id, statut="bloquee")
    assert cartes.autoriser(proc.message_autorisation(carte.jeton, 1_000, "X")).motif == \
        "carte_bloquee"
    cartes.regler(awa, carte.id, statut="active")
    assert cartes.autoriser(proc.message_autorisation(carte.jeton, 1_000, "X")).approuvee


def test_achat_a_l_etranger_avec_frais(cartes: Cartes, awa: str,
                                       proc: SimulateurProcesseur) -> None:
    carte = cartes.emettre(awa)
    cartes.regler(awa, carte.id, etranger=True)
    m = proc.message_autorisation(carte.jeton, 32_798, "Fnac Paris", pays="FR", devise="EUR",
                                  montant_origine=5_000)        # 50,00 € au taux fixe
    assert cartes.autoriser(m).approuvee
    cartes.compenser(m["id"], 32_798)
    assert cartes.pf.solde(awa) == 100_000 - 32_798 - 327
    assert cartes.livre.solde("FRAIS-XOF") == 327


def test_plafond_jour_sous_la_concurrence(cartes: Cartes, awa: str,
                                          proc: SimulateurProcesseur) -> None:
    carte = cartes.emettre(awa)
    cartes.regler(awa, carte.id, plafond_jour=50_000)
    messages = [proc.message_autorisation(carte.jeton, 10_000, f"M{i}") for i in range(8)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(d.approuvee for d in pool.map(cartes.autoriser, messages)) == 5


def test_annulation_et_expiration(cartes: Cartes, awa: str, proc: SimulateurProcesseur,
                                  horloge: Horloge) -> None:
    carte = cartes.emettre(awa)
    m1 = proc.message_autorisation(carte.jeton, 10_000, "Taxi")
    m2 = proc.message_autorisation(carte.jeton, 20_000, "Pharmacie")
    cartes.autoriser(m1)
    cartes.autoriser(m2)
    cartes.annuler(m1["id"])
    assert cartes.pf.solde(awa) == 80_000
    horloge.avancer(days=8)
    assert cartes.expirer() == 1
    assert cartes.pf.solde(awa) == 100_000
    cartes.compenser(m2["id"], 20_000)                         # présentation tardive
    assert cartes.pf.solde(awa) == 80_000


def test_compensation_au_dela_du_solde_cree_une_creance(cartes: Cartes, awa: str,
                                                        proc: SimulateurProcesseur,
                                                        horloge: Horloge) -> None:
    carte = cartes.emettre(awa)
    m = proc.message_autorisation(carte.jeton, 90_000, "Hôtel Terrou-Bi", mcc="7011")
    cartes.autoriser(m)
    cartes.compenser(m["id"], 105_000)                         # extras de l'hôtel
    assert cartes.pf.solde(awa) == 0
    assert cartes.livre.solde("CREANCES-CARTES-XOF") == 5_000
    assert cartes.carte(carte.id).statut == "bloquee"


def test_remboursement_commercant(cartes: Cartes, awa: str, proc: SimulateurProcesseur) -> None:
    carte = cartes.emettre(awa)
    m = proc.message_autorisation(carte.jeton, 25_000, "Jumia")
    cartes.autoriser(m)
    cartes.compenser(m["id"], 25_000)
    cartes.rembourser(m["id"], 25_000, "rb-1")
    cartes.rembourser(m["id"], 25_000, "rb-1")
    assert cartes.pf.solde(awa) == 100_000
