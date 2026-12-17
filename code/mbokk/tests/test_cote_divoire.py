"""Un pays de plus dans la cellule de l'union : la Côte d'Ivoire (chapitre 26)."""
from dataclasses import replace

import pytest
from psycopg_pool import ConnectionPool

from mbokk.cellules import PAYS, numero_invalide, pays_du_telephone, verifier_pays
from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.plan.modele import (
    COTE_DIVOIRE,
    Hypotheses,
    avec_cellule,
    economie_au_plateau,
    projeter,
    synthese,
)
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles


def test_pays_lu_dans_l_indicatif() -> None:
    assert pays_du_telephone("+2250701020304").code == "CI"
    assert pays_du_telephone("+221771234567").code == "SN"
    with pytest.raises(ValueError):
        pays_du_telephone("+237670000000")              # le Cameroun a sa propre cellule


def test_un_pays_incomplet_ne_s_ouvre_pas() -> None:
    assert verifier_pays(PAYS["CI"]) == []
    incomplet = replace(PAYS["CI"], renseignement_financier="à désigner", langues=("fr", "dyu"))
    problemes = verifier_pays(incomplet, langues_disponibles={"fr", "wo"})
    assert "textes USSD absents pour la langue dyu" in problemes
    assert "renseignement_financier : à renseigner avant l'ouverture" in problemes
    assert verifier_pays(replace(PAYS["CI"], indicatif="221"))


def test_envoi_dakar_abidjan_est_une_ecriture_interne(reserve: ConnectionPool) -> None:
    livre = GrandLivre(reserve)
    livre.ouvrir_compte("CANT-XOF", "Cantonnement", "XOF", "actif")
    livre.ouvrir_compte("FRAIS-XOF", "Frais", "XOF", "produit")
    pf = Portefeuilles(reserve, livre, b"secret")
    ndeye = pf.ouvrir("771000001", "Ndèye Diop")
    kouassi = pf.ouvrir("+225 07 01 02 03 04", "Kouassi Yao")
    assert pays_du_telephone(kouassi.telephone).code == "CI"
    livre.passer("depot", "Dépôt", [Ligne("CANT-XOF", debit=50_000),
                                     Ligne(ndeye.compte, credit=50_000)])
    devis, jeton = pf.devis_envoi(ndeye.id, "+2250701020304", 20_000)
    assert devis.frais == 0                      # même cellule : un envoi entre clientes
    pf.envoyer(ndeye.id, jeton)
    assert livre.solde(kouassi.compte) == 20_000 and livre.solde(ndeye.compte) == 30_000
    with pytest.raises(OperationRefusee) as e:
        pf.devis_envoi(ndeye.id, "+225 01 02 03 04", 5_000)     # ancien numéro à 8 chiffres
    assert e.value.code == "numero_invalide"


def test_la_cote_d_ivoire_dans_le_plan() -> None:
    h = Hypotheses()
    avec = avec_cellule(h, COTE_DIVOIRE)
    p, q = projeter(h), projeter(avec)
    assert q.loc[30:, "revenus"].sum() > p.loc[30:, "revenus"].sum()
    assert q.loc[1:29, "resultat"].equals(p.loc[1:29, "resultat"])     # rien avant l'ouverture
    assert economie_au_plateau("ci", avec)["resultat_mensuel"] > 0
    assert synthese(q, avec).besoin_financement >= synthese(p, h).besoin_financement


def test_ancien_numero_ivoirien_a_huit_chiffres() -> None:
    assert numero_invalide("+2250701020304") is None
    assert numero_invalide("+221771234567") is None
    assert "8 chiffres" in (numero_invalide("+22501020304") or "")
    assert numero_invalide("+22177123456") == "Un numéro en +221 a 9 chiffres après l'indicatif"
