"""Paiements marchands et avance sur encaissements (chapitre 25)."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from psycopg_pool import ConnectionPool

from mbokk.avances.api import Avances, Historique, calculer_offre, jours_pour_rembourser
from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles


class Horloge:
    def __init__(self) -> None:
        self.t = datetime(2027, 3, 1, 10, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t


@pytest.fixture
def monde(reserve: ConnectionPool) -> tuple[Avances, Portefeuilles, GrandLivre, Horloge, dict]:
    livre = GrandLivre(reserve)
    for code, nature in (("CANT-XOF", "actif"), ("FRAIS-XOF", "produit")):
        livre.ouvrir_compte(code, code, "XOF", nature)
    h = Horloge()
    pf = Portefeuilles(reserve, livre, b"secret", horloge=h)
    av = Avances(reserve, livre, pf, horloge=h)
    gens = {"moussa": pf.ouvrir("771230001", "Moussa Ba, boutique"),
            "awa": pf.ouvrir("771230002", "Awa Fall")}
    livre.passer("depot-awa", "Dépôt", [Ligne("CANT-XOF", debit=6_000_000),
                                         Ligne(gens["awa"].compte, credit=6_000_000)])
    return av, pf, livre, h, gens


def test_encaissement_paie_la_commission(monde: tuple) -> None:
    av, pf, livre, _, g = monde
    r = av.encaisser(g["awa"].id, "771230001", 10_000, "k1")
    assert (r["commission"], r["prelevement"]) == (80, 0)
    assert livre.solde(g["moussa"].compte) == 9_920 and livre.solde("FRAIS-XOF") == 80
    assert av.encaisser(g["awa"].id, "771230001", 10_000, "k1") == r     # rejeu
    assert livre.solde(g["moussa"].compte) == 9_920


def test_regles_de_l_offre() -> None:
    nouveau = calculer_offre(Historique(600_000, 200_000, 20, 30))
    assert not nouveau.possible and len(nouveau.raisons) == 2
    regulier = calculer_offre(Historique(1_800_000, 600_000, 70, 200))
    assert regulier.montant == 240_000 and regulier.cout_estime == 5_425
    assert Decimal("0.05") <= regulier.taux <= Decimal("0.20")
    en_baisse = calculer_offre(Historique(1_800_000, 300_000, 70, 200))
    assert "encaissements en forte baisse ce dernier mois" in en_baisse.raisons
    gros = calculer_offre(Historique(9_000_000, 3_000_000, 85, 400))
    assert gros.montant == 1_000_000                                  # plafond


def test_avance_puis_remboursement_par_les_encaissements(monde: tuple) -> None:
    av, pf, livre, h, g = monde
    assert not av.offre(g["moussa"].id).possible
    debut = h.t
    for jour in range(100):                       # 20 000 F par jour pendant 100 jours
        h.t = debut + timedelta(days=jour)
        av.encaisser(g["awa"].id, "771230001", 20_000, f"j{jour}")
    o = av.offre(g["moussa"].id)
    assert o.montant == 240_000 and o.possible
    with pytest.raises(OperationRefusee) as e:
        av.accepter(g["moussa"].id, 240_000)
    assert e.value.code == "fonds_imf_insuffisants"
    av.approvisionner_imf(5_000_000, "lot-1")
    avant = livre.solde(g["moussa"].compte)
    av.accepter(g["moussa"].id, 200_000)
    assert livre.solde(g["moussa"].compte) == avant + 200_000
    assert av.offre(g["moussa"].id).raisons == ("une avance est déjà en cours",)
    jours = 0
    while av.avance_en_cours(g["moussa"].id):
        jours += 1
        h.t += timedelta(days=1)
        r = av.encaisser(g["awa"].id, "771230001", 20_000, f"r{jours}")
        assert r["prelevement"] > 0
    assert 30 <= jours <= 90
    rendu = livre.solde("IMF-XOF") - (5_000_000 - 200_000)
    # Tout le principal est revenu, avec des intérêts sous le taux de l'usure (24 % l'an).
    assert 200_000 < rendu < 200_000 * (1 + Decimal("0.24") * jours / 365)


def test_prelevement_ne_depasse_jamais_le_reste(monde: tuple) -> None:
    av, pf, livre, h, g = monde
    debut = h.t
    for jour in range(100):
        h.t = debut + timedelta(days=jour)
        av.encaisser(g["awa"].id, "771230001", 20_000, f"j{jour}")
    av.approvisionner_imf(1_000_000, "lot")
    av.accepter(g["moussa"].id, 25_000)
    h.t += timedelta(days=10)
    r = av.encaisser(g["awa"].id, "771230001", 1_000_000, "gros")
    attendu = 25_000 + round(25_000 * 0.22 * 10 / 365)      # principal + 10 jours d'intérêts
    assert r["prelevement"] == attendu and av.avance_en_cours(g["moussa"].id) is None


def test_retard_signale_apres_l_echeance(monde: tuple) -> None:
    av, pf, livre, h, g = monde
    debut = h.t
    for jour in range(100):
        h.t = debut + timedelta(days=jour)
        av.encaisser(g["awa"].id, "771230001", 20_000, f"j{jour}")
    av.approvisionner_imf(1_000_000, "lot")
    a = av.accepter(g["moussa"].id, 100_000)
    assert av.en_retard(h.t.date() + timedelta(days=119)) == []
    retard = av.en_retard(h.t.date() + timedelta(days=121))
    assert [x["id"] for x in retard] == [a["avance"]]


def test_simulation_du_remboursement() -> None:
    jours, payes, reste = jours_pour_rembourser(200_000, Decimal("0.17"), [20_000] * 200)
    assert jours is not None and 55 <= jours <= 65 and reste == 0
    assert 0 < payes < 200_000 * 0.22 * jours / 365            # moins qu'un an d'intérêts plein
    jours, _, reste = jours_pour_rembourser(200_000, Decimal("0.17"), [5_000] * 100)
    assert jours is None and reste > 0
