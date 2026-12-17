from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from psycopg_pool import ConnectionPool

from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.paiements.api import (
    ConfigRail,
    DelaiDepasse,
    Paiements,
    SimulateurRail,
    simulateur_pispi,
    simulateur_sepa_instant,
)
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles, frais_pispi, grille

FATOU = "+221773333333"           # cliente d'un autre établissement, joignable par PI-SPI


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
def rail() -> SimulateurRail:
    sim = simulateur_pispi(b"cle-pispi")
    sim.comptes.update({FATOU: "Fatou Sow", "+221774444444": "Ibou Fall"})
    return sim


@pytest.fixture
def pay(reserve: ConnectionPool, horloge: Horloge, rail: SimulateurRail) -> Paiements:
    livre = GrandLivre(reserve)
    for code, nature in [("CANT-XOF", "actif"), ("FRAIS-XOF", "produit"),
                         ("TRANSIT-XOF", "passif"), ("PISPI-XOF", "actif")]:
        livre.ouvrir_compte(code, code, "XOF", nature)
    pf = Portefeuilles(reserve, livre, b"devis", horloge=horloge)
    cfg = ConfigRail(rail, "PISPI-XOF", "TRANSIT-XOF",
                     lambda m, cumul, jour: frais_pispi(m, cumul, grille(jour)))
    return Paiements(reserve, livre, pf, {"PISPI": cfg}, b"paiements", horloge=horloge)


@pytest.fixture
def awa(pay: Paiements) -> str:
    c = pay.pf.ouvrir("771111111", "Awa Ndiaye")
    pay.pf.changer(c.id, auteur="test", niveau=2)
    pay.livre.passer("init-awa", "Approvisionnement", [Ligne("CANT-XOF", debit=200_000),
                                                       Ligne(c.compte, credit=200_000)])
    return c.id


def envoyer(pay: Paiements, client: str, montant: int, dest: str = FATOU,
            nom: str = "Fatou Sow") -> tuple[str, str]:
    devis, jeton = pay.devis(client, "PISPI", dest, nom, montant)
    return devis["id"], pay.emettre(client, jeton)


def test_envoi_confirme_et_rapproche(pay: Paiements, awa: str, rail: SimulateurRail) -> None:
    pid, etat = envoyer(pay, awa, 25_000)
    assert etat == "confirme"
    assert pay.etat(pid)["frais"] == 125                       # 0,5 % au-delà du seuil gratuit
    assert pay.pf.solde(awa) == 200_000 - 25_125
    assert pay.livre.solde("TRANSIT-XOF") == 0
    assert pay.livre.solde("PISPI-XOF") == -25_000             # dû au rail, réglé par la banque
    assert pay.livre.solde("FRAIS-XOF") == 125
    assert pay.rapprocher("PISPI", rail.releve()) == []


def test_gratuit_jusqu_a_8000_cumules(pay: Paiements, awa: str) -> None:
    premier, _ = envoyer(pay, awa, 5_000)
    second, _ = envoyer(pay, awa, 5_000)
    assert (pay.etat(premier)["frais"], pay.etat(second)["frais"]) == (0, 25)


def test_refus_rend_tout(pay: Paiements, awa: str, rail: SimulateurRail) -> None:
    rail.scenarios[FATOU] = "refus"
    pid, etat = envoyer(pay, awa, 25_000)
    assert etat == "annule"
    assert pay.pf.solde(awa) == 200_000                        # frais compris
    assert "refusé" in pay.etat(pid)["motif"]


def test_delai_depasse_puis_confirme(pay: Paiements, awa: str, rail: SimulateurRail,
                                     horloge: Horloge) -> None:
    rail.scenarios[FATOU] = "delai"
    pid, etat = envoyer(pay, awa, 25_000)
    assert etat == "envoye"                                    # on ne sait pas : on ne rend rien
    assert pay.pf.solde(awa) == 200_000 - 25_125
    horloge.avancer(minutes=1)
    pay.traiter_en_attente()
    assert pay.etat(pid)["etat"] == "confirme"
    assert rail.appels_envoyer == 1                            # jamais envoyé deux fois


def test_delai_depasse_puis_refus(pay: Paiements, awa: str, rail: SimulateurRail,
                                  horloge: Horloge) -> None:
    rail.scenarios[FATOU] = "delai_refus"
    pid, _ = envoyer(pay, awa, 25_000)
    horloge.avancer(minutes=1)
    pay.traiter_en_attente()
    assert pay.etat(pid)["etat"] == "annule" and pay.pf.solde(awa) == 200_000


def test_paiement_lent(pay: Paiements, awa: str, rail: SimulateurRail, horloge: Horloge) -> None:
    rail.scenarios[FATOU] = "lent"
    pid, etat = envoyer(pay, awa, 25_000)
    assert etat == "envoye"
    for _ in range(3):
        horloge.avancer(minutes=15)
        pay.traiter_en_attente()
    assert pay.etat(pid)["etat"] == "confirme"


def test_reprise_apres_arret_entre_reservation_et_envoi(pay: Paiements, awa: str,
                                                        horloge: Horloge) -> None:
    devis, jeton = pay.devis(awa, "PISPI", FATOU, "Fatou Sow", 25_000)
    pay._reserver(_creer(pay, awa, jeton))
    assert pay.etat(devis["id"])["etat"] == "reserve"         # le programme « s'arrête » ici
    horloge.avancer(minutes=1)                                 # le travailleur passe plus tard
    pay.traiter_en_attente()
    assert pay.etat(devis["id"])["etat"] == "confirme"


def _creer(pay: Paiements, client: str, jeton: str) -> dict[str, object]:
    """Crée le paiement sans le faire avancer, comme si le programme s'arrêtait aussitôt."""
    from mbokk import jetons
    d = jetons.lire(jeton, pay.secret)
    with pay.reserve.connection() as cx:
        cx.execute("INSERT INTO paiements(id, client, rail, devise, montant, frais, beneficiaire, "
                   "nom_beneficiaire) VALUES (%s, %s, 'PISPI', 'XOF', %s, %s, %s, %s)",
                   (d["id"], client, d["montant"], d["frais"], d["beneficiaire"], d["nom"]))
    return pay.etat(d["id"])


def test_reprise_apres_arret_entre_envoi_et_enregistrement(pay: Paiements, awa: str,
                                                           rail: SimulateurRail,
                                                           horloge: Horloge) -> None:
    from mbokk.paiements.rails import Ordre
    devis, jeton = pay.devis(awa, "PISPI", FATOU, "Fatou Sow", 25_000)
    p = _creer(pay, awa, jeton)
    pay._reserver(p)
    # Le rail a exécuté l'ordre, mais le programme s'est arrêté avant de l'enregistrer.
    rail.envoyer(Ordre(devis["id"], 25_000, "XOF", FATOU, "Fatou Sow"))
    horloge.avancer(minutes=1)
    pay.traiter_en_attente()
    assert pay.etat(devis["id"])["etat"] == "confirme"
    assert len(rail.ordres) == 1 and pay.pf.solde(awa) == 200_000 - 25_125


def test_statut_inconnu_jamais_rembourse_automatiquement(pay: Paiements, awa: str,
                                                         rail: SimulateurRail,
                                                         horloge: Horloge) -> None:
    rail.scenarios[FATOU] = "delai"

    def injoignable(reference: str) -> object:
        raise DelaiDepasse("rail injoignable")

    pid, _ = envoyer(pay, awa, 25_000)
    rail.interroger = injoignable  # type: ignore[method-assign,assignment]
    horloge.avancer(hours=25)
    pay.traiter_en_attente()
    p = pay.etat(pid)
    assert (p["etat"], p["a_examiner"]) == ("envoye", True)    # une personne doit regarder
    assert pay.livre.solde("TRANSIT-XOF") == 25_125            # l'argent reste en transit


def test_deux_travailleurs_en_meme_temps(pay: Paiements, awa: str, rail: SimulateurRail,
                                         horloge: Horloge) -> None:
    rail.scenarios[FATOU] = "delai"
    pids = [envoyer(pay, awa, 1_000 + i)[0] for i in range(10)]
    horloge.avancer(minutes=1)
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(lambda _: pay.traiter_en_attente(), range(4))) == 10
    assert all(pay.etat(p)["etat"] == "confirme" for p in pids)
    assert pay.livre.solde("TRANSIT-XOF") == 0


def test_verification_du_beneficiaire(pay: Paiements, awa: str) -> None:
    devis, _ = pay.devis(awa, "PISPI", FATOU, "Fatou Sow", 1_000)
    assert devis["correspondance"] == "oui"
    devis, _ = pay.devis(awa, "PISPI", FATOU, "Fatou So", 1_000)
    assert (devis["correspondance"], devis["nom_connu"]) == ("proche", "Fatou Sow")
    devis, jeton = pay.devis(awa, "PISPI", FATOU, "Moussa Ba", 1_000)
    assert devis["correspondance"] == "non"
    with pytest.raises(OperationRefusee) as e:
        pay.emettre(awa, jeton)
    assert e.value.code == "beneficiaire_non_verifie"
    assert pay.emettre(awa, jeton, accepte_risque=True) == "confirme"


def test_reception(pay: Paiements, awa: str, rail: SimulateurRail) -> None:
    corps, sig = rail.notification_entrante("R-001", "+221771111111", 15_000, "Banque Atlantique")
    assert pay.recevoir("PISPI", corps, sig) == {"statut": "creditee", "motif": None}
    assert pay.recevoir("PISPI", corps, sig)["statut"] == "creditee"     # même notification
    assert pay.pf.solde(awa) == 215_000
    with pytest.raises(OperationRefusee, match="authentifiée"):
        pay.recevoir("PISPI", corps.replace(b"15000", b"99000"), sig)
    corps, sig = rail.notification_entrante("R-002", "+221779999999", 1_000, "Wave")
    assert pay.recevoir("PISPI", corps, sig) == {"statut": "rejetee",
                                                  "motif": "destinataire_inconnu"}


def test_reception_au_dela_du_plafond_des_avoirs(pay: Paiements, awa: str,
                                                 rail: SimulateurRail) -> None:
    corps, sig = rail.notification_entrante("R-003", "+221771111111", 3_900_000, "Ecobank")
    assert pay.recevoir("PISPI", corps, sig)["statut"] == "rejetee"
    assert pay.pf.solde(awa) == 200_000


def test_rapprochement_detecte_les_ecarts(pay: Paiements, awa: str, rail: SimulateurRail) -> None:
    pid, _ = envoyer(pay, awa, 25_000)
    ecarts = pay.rapprocher("PISPI", [("P-INCONNU", 5_000)])
    assert any("P-INCONNU" in e for e in ecarts)
    assert any(pid in e and "absent" in e for e in ecarts)


def test_cellule_europe_sepa_instant(reserve: ConnectionPool, horloge: Horloge) -> None:
    livre = GrandLivre(reserve)
    for code, nature in [("CANT-EUR", "actif"), ("FRAIS-EUR", "produit"),
                         ("TRANSIT-EUR", "passif"), ("SEPA-EUR", "actif")]:
        livre.ouvrir_compte(code, code, "EUR", nature)
    sepa = simulateur_sepa_instant(b"cle-sepa")
    sepa.comptes["FR7630006000011234567890189"] = "Mariama Diallo"
    pf = Portefeuilles(reserve, livre, b"devis", indicatif="33", devise="EUR", horloge=horloge)
    pay = Paiements(reserve, livre, pf, {"SEPA_INST": ConfigRail(
        sepa, "SEPA-EUR", "TRANSIT-EUR", lambda m, c, j: 0)}, b"p", horloge=horloge)
    fatou = pf.ouvrir("0612345678", "Fatou Ndiaye")
    pf.changer(fatou.id, auteur="test", niveau=2)
    livre.passer("init", "Virement reçu", [Ligne("CANT-EUR", debit=50_000),
                                           Ligne(fatou.compte, credit=50_000)])
    devis, jeton = pay.devis(fatou.id, "SEPA_INST", "FR7630006000011234567890189",
                             "Mariama Diallo", 15_000)                # 150,00 €
    assert devis["frais"] == 0
    assert pay.emettre(fatou.id, jeton) == "confirme"
    assert pf.solde(fatou.id) == 35_000


def test_sorties_suspendues(pay: Paiements, awa: str, reserve: ConnectionPool) -> None:
    """Chapitre 20 : un écart de rapprochement suspend les paiements sortants."""
    from mbokk.portefeuilles.api import OperationRefusee
    from mbokk.suspensions import lever, suspendre
    with reserve.connection() as cx:
        sid = suspendre(cx, "écart de rapprochement", "rapprochement automatique")
    devis, jeton = pay.devis(awa, "PISPI", FATOU, "Fatou Sow", 10_000)
    with pytest.raises(OperationRefusee) as e:
        pay.emettre(awa, jeton)
    assert e.value.code == "service_indisponible"
    with reserve.connection() as cx:
        with pytest.raises(ValueError):
            lever(cx, sid, "rapprochement automatique", "moi-même")
        lever(cx, sid, "aissatou.finance", "Frais bancaires régularisés, écriture 4 812")
    assert pay.emettre(awa, jeton) == "confirme"
