from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

import pytest
from psycopg_pool import ConnectionPool

from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles
from mbokk.tontine.api import Tontines, eur_pour_xof, tirer_ordre, xof_vers_eur

DEBUT = date(2027, 1, 4)


class Horloge:
    def __init__(self) -> None:
        self.maintenant = datetime(2027, 1, 4, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.maintenant

    def avancer(self, **duree: float) -> None:
        self.maintenant += timedelta(**duree)


@pytest.fixture
def horloge() -> Horloge:
    return Horloge()


@pytest.fixture
def tn(reserve: ConnectionPool, horloge: Horloge) -> Tontines:
    livre = GrandLivre(reserve)
    for code, dev, nature in [("CANT-XOF", "XOF", "actif"), ("CANT-EUR", "EUR", "actif"),
                              ("FX-XOF", "XOF", "actif"), ("FX-EUR", "EUR", "actif"),
                              ("FRAIS-EUR", "EUR", "produit")]:
        livre.ouvrir_compte(code, code, dev, nature)
    return Tontines(reserve, livre, Portefeuilles(reserve, livre, b"d", horloge=horloge),
                    horloge=horloge)


def membre(tn: Tontines, tel: str, nom: str, solde: int = 100_000) -> str:
    c = tn.pf.ouvrir(tel, nom)
    tn.livre.passer(f"init-{c.id}", "Appro", [Ligne("CANT-XOF", debit=solde),
                                              Ligne(c.compte, credit=solde)])
    return c.id


@pytest.fixture
def cercle(tn: Tontines) -> tuple[str, list[str]]:
    """« Vendeuses de Castors » : quatre membres, 10 000 F par semaine."""
    ids = [membre(tn, f"77000000{i}", n) for i, n in
           enumerate(["Ndèye Fall", "Khady Sow", "Awa Ndiaye", "Coumba Diop"])]
    cid = tn.creer(ids[0], "Vendeuses de Castors", 10_000, 7, 4)
    for i in range(1, 4):
        tn.ajouter(cid, ids[0], f"77000000{i}")
    return cid, ids


def test_tirage_reproductible() -> None:
    m = ["C-B", "C-A", "C-D", "C-C"]
    assert tirer_ordre(m, "graine-publiee") == tirer_ordre(list(reversed(m)), "graine-publiee")
    assert sorted(tirer_ordre(m, "x")) == sorted(m)


def test_un_tour_complet(tn: Tontines, cercle: tuple[str, list[str]]) -> None:
    cid, ids = cercle
    ordre = tn.demarrer(cid, ids[0], DEBUT, graine="castors-2027")
    assert ordre == tirer_ordre(ids, "castors-2027")
    for m in ids[:3]:
        tn.cotiser(cid, m)
    seq = tn.cercle(cid)["compte"]
    assert tn.livre.solde(seq) == 30_000                       # on attend la dernière
    tn.cotiser(cid, ids[3])
    assert tn.livre.solde(seq) == 0                            # versé automatiquement
    assert tn.pf.solde(ordre[0]) == 100_000 - 10_000 + 40_000


def test_versement_attend_le_retardataire(tn: Tontines, cercle: tuple[str, list[str]],
                                          horloge: Horloge) -> None:
    cid, ids = cercle
    ordre = tn.demarrer(cid, ids[0], DEBUT, graine="g")
    for m in ordre[:3]:
        tn.cotiser(cid, m)
    horloge.avancer(days=2)
    assert tn.echeances(cid) == [ordre[3]]
    tableau = tn.tableau(cid, ids[1])
    assert tableau[0]["manquants"] == [ordre[3]] and tableau[0]["statut"] == "ouvert"
    assert tn.cotiser(cid, ordre[3])["en_retard"]
    assert tn.tableau(cid, ids[1])[0]["statut"] == "verse"
    assert tn.ponctualite(ordre[3]) == {"a_l_heure": 0, "en_retard": 1}


def test_prelevement_automatique(tn: Tontines, cercle: tuple[str, list[str]],
                                 horloge: Horloge) -> None:
    cid, ids = cercle
    ordre = tn.demarrer(cid, ids[0], DEBUT, graine="g")
    for m in ids:
        tn.choisir_prelevement(cid, m, True)
    assert tn.echeances(cid) == []
    assert tn.tableau(cid, ids[0])[0]["statut"] == "verse"
    assert tn.pf.solde(ordre[0]) == 130_000


def test_retardataire_d_abord_le_tour_le_plus_ancien(tn: Tontines,
                                                     cercle: tuple[str, list[str]],
                                                     horloge: Horloge) -> None:
    cid, ids = cercle
    ordre = tn.demarrer(cid, ids[0], DEBUT, graine="g")
    for m in ordre[:3]:
        tn.cotiser(cid, m)
    horloge.avancer(days=8)
    for m in ordre[:3]:
        assert tn.cotiser(cid, m)["tour"] == 2
    assert tn.cotiser(cid, ordre[3])["tour"] == 1              # rattrape le tour 1 d'abord
    assert tn.tableau(cid, ids[0])[0]["statut"] == "verse"
    assert tn.tableau(cid, ids[0])[1]["statut"] == "ouvert"


def test_cercle_complet_jusqu_au_bout(tn: Tontines, cercle: tuple[str, list[str]],
                                      horloge: Horloge) -> None:
    cid, ids = cercle
    tn.demarrer(cid, ids[0], DEBUT, graine="g")
    for _ in range(4):
        for m in ids:
            tn.cotiser(cid, m)
        horloge.avancer(days=7)
    assert tn.cercle(cid)["statut"] == "termine"
    assert all(tn.pf.solde(m) == 100_000 for m in ids)         # chacun a reçu ce qu'il a versé
    assert tn.livre.solde(tn.cercle(cid)["compte"]) == 0


def test_regles_de_la_presidente(tn: Tontines, cercle: tuple[str, list[str]]) -> None:
    cid, ids = cercle
    intrus = membre(tn, "779999999", "Intrus")
    with pytest.raises(OperationRefusee, match="présidente"):
        tn.ajouter(cid, ids[1], "779999999")
    with pytest.raises(OperationRefusee, match="complet"):
        tn.ajouter(cid, ids[0], "779999999")
    tn.demarrer(cid, ids[0], DEBUT, graine="g")
    with pytest.raises(OperationRefusee, match="membre"):
        tn.cotiser(cid, intrus)
    with pytest.raises(OperationRefusee, match="membres"):
        tn.tableau(cid, intrus)


def test_ordre_par_accord(tn: Tontines) -> None:
    ids = [membre(tn, f"77100000{i}", f"Sœur {i}") for i in range(3)]
    cid = tn.creer(ids[0], "Sœurs de Kaolack", 25_000, 30, 3, mode_ordre="accord")
    for i in (1, 2):
        tn.ajouter(cid, ids[0], f"77100000{i}")
    with pytest.raises(OperationRefusee):
        tn.demarrer(cid, ids[0], DEBUT, ordre=[ids[0], ids[0], ids[1]])
    assert tn.demarrer(cid, ids[0], DEBUT, ordre=[ids[2], ids[0], ids[1]])[0] == ids[2]


def test_conversion_euro_franc() -> None:
    assert eur_pour_xof(25_000) == 3_812                       # 38,12 € donnent au moins 25 000 F
    assert xof_vers_eur(75_000) == 11_433                      # 114,33 €


def test_cercle_mixte_paris_kaolack(tn: Tontines, reserve: ConnectionPool) -> None:
    soeurs = [membre(tn, f"77200000{i}", f"Sœur {i}") for i in range(2)]
    fatou = tn.pf.ouvrir("+33612345678", "Fatou Ndiaye")
    tn.livre.ouvrir_compte("W-EUR-FATOU", "Fatou en euros", "EUR", "passif", client=True)
    with reserve.connection() as cx:                            # son portefeuille en euros
        cx.execute("UPDATE clients SET compte = 'W-EUR-FATOU' WHERE id = %s", (fatou.id,))
    tn.livre.passer("init-fatou", "Virement", [Ligne("CANT-EUR", debit=20_000),
                                               Ligne("W-EUR-FATOU", credit=20_000)])
    cid = tn.creer(soeurs[0], "Famille de Kaolack", 25_000, 30, 3, mode_ordre="accord")
    tn.ajouter(cid, soeurs[0], "772000001")
    tn.ajouter(cid, soeurs[0], "+33612345678")
    tn.demarrer(cid, soeurs[0], DEBUT, ordre=[fatou.id, *soeurs])
    paiement = tn.cotiser(cid, fatou.id)
    assert paiement == {"tour": 1, "paye": 3_812 + 38, "devise": "EUR", "en_retard": False}
    for s in soeurs:
        tn.cotiser(cid, s)
    assert tn.livre.solde("W-EUR-FATOU") == 20_000 - 3_850 + 11_433
    assert tn.livre.balance()["XOF"][0] == tn.livre.balance()["XOF"][1]


def test_cotisations_simultanees(tn: Tontines, cercle: tuple[str, list[str]]) -> None:
    cid, ids = cercle
    ordre = tn.demarrer(cid, ids[0], DEBUT, graine="g")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda m: tn.cotiser(cid, m), ids))
    assert tn.livre.solde(tn.cercle(cid)["compte"]) == 0
    assert tn.pf.solde(ordre[0]) == 130_000


def test_sante_des_cercles(tn: Tontines, cercle: tuple[str, list[str]],
                           horloge: Horloge) -> None:
    cid, ids = cercle
    ordre = tn.demarrer(cid, ids[0], DEBUT, graine="g")
    for m in ordre[:3]:
        tn.cotiser(cid, m)
    horloge.avancer(days=2)
    tn.cotiser(cid, ordre[3])
    (s,) = tn.sante()
    assert (s["cotisations"], s["pct_a_l_heure"], s["tours_verses"]) == (4, 75, 1)


def test_retards_vus_le_jour_j(tn: Tontines, cercle: tuple[str, list[str]],
                               horloge: Horloge) -> None:
    """Le score de crédit (chapitre 16) voit les retards tels qu'ils étaient le jour J."""
    cid, ids = cercle
    tn.demarrer(cid, ids[0], DEBUT, ordre=ids)
    echeance = tn.cercle(cid)["debut"]                    # échéance du premier tour
    horloge.maintenant = datetime.combine(echeance + timedelta(days=3), datetime.min.time(),
                                          tzinfo=UTC)
    tn.cotiser(cid, ids[1])                               # payée avec 3 jours de retard
    jour = echeance + timedelta(days=5)
    assert tn.retards(ids[1], jour) == [3]
    assert tn.retards(ids[2], jour) == [5]               # pas encore payée : 5 jours
    assert tn.retards(ids[1], echeance + timedelta(days=2)) == [2]   # vu avant le paiement
    assert tn.retards(ids[1], echeance) == []            # pas encore due
