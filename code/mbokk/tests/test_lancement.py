"""Chapitre 23 : liquidité des agents et cohortes, sur données synthétiques."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from mbokk.donnees.cohortes import courbe, retention
from mbokk.donnees.synthetiques import Generateur, Parametres
from mbokk.reseau.liquidite import Calendrier, cibles_prevues, flux_agents, simuler

TABASKI = date(2027, 5, 17)


@pytest.fixture(scope="module")
def jeu() -> dict[str, pd.DataFrame]:
    # Autant de clientes par agent que dans le jeu du chapitre : 100.
    return Generateur(Parametres(nb_clients=1_500, nb_agents=15,
                                 attrition_mensuelle=0.04)).tout()


def test_calendrier_appris(jeu: dict[str, pd.DataFrame]) -> None:
    fl = flux_agents(jeu["operations"])
    j = fl.index.get_level_values("jour")
    cal = Calendrier.apprendre(fl[(j >= date(2027, 2, 1)) & (j < date(2027, 4, 1))],
                               fetes=(TABASKI,))
    assert cal.par_jour_du_mois[27] > 2 * cal.par_jour_du_mois[14]     # le 28, les salaires
    assert cal.facteur(date(2027, 5, 15)) == pytest.approx(
        cal.par_jour_du_mois[14] * cal.facteur_veille_fete)


def test_cibles_suivent_le_calendrier() -> None:
    jours = pd.date_range("2027-04-01", periods=28).date
    hist = pd.DataFrame({"entrees": 100_000.0, "sorties": 300_000.0}, index=jours)
    cal = Calendrier(par_jour_du_mois=tuple(3.0 if d == 28 else 1.0 for d in range(1, 32)))
    ordinaire = cibles_prevues(hist, date(2027, 5, 14), cal)
    paie = cibles_prevues(hist, date(2027, 5, 28), cal)
    assert paie.especes == pytest.approx(3 * ordinaire.especes)


def test_la_prevision_refuse_moins_a_immobilisation_egale(
        jeu: dict[str, pd.DataFrame]) -> None:
    o = jeu["operations"]
    fl = flux_agents(o)
    j = fl.index.get_level_values("jour")
    cal = Calendrier.apprendre(fl[(j >= date(2027, 2, 1)) & (j < date(2027, 4, 1))],
                               fetes=(TABASKI,))
    fixe = simuler(o, date(2027, 4, 1), "fixe", cal, reglage=1.2)
    prevue = simuler(o, date(2027, 4, 1), "prevision", cal, reglage=0.6)
    assert prevue.immobilise_moyen <= fixe.immobilise_moyen * 1.05
    assert prevue.taux_retraits_refuses < fixe.taux_retraits_refuses / 2


def test_cohortes(jeu: dict[str, pd.DataFrame]) -> None:
    t = retention(jeu["operations"])
    assert (t[0] == 1.0).all()
    assert np.isnan(t.iloc[-1, -1])                       # âge pas encore vécu : vide
    c = courbe(t)
    assert list(c.index) == sorted(c.index) and c.is_monotonic_decreasing
    profils = jeu["clients"].set_index("client")["profil"]
    o = jeu["operations"]
    etud = courbe(retention(o[o["client"].map(profils) == "etudiant"]))
    comm = courbe(retention(o[o["client"].map(profils) == "commercante"]))
    assert etud.iloc[-1] < comm.iloc[-1]


def test_sans_attrition_rien_ne_change() -> None:
    a = Generateur(Parametres(nb_clients=300)).tout()["operations"]
    b = Generateur(Parametres(nb_clients=300, attrition_mensuelle=0.0)).tout()["operations"]
    assert a.equals(b)


def test_taille_d_une_experience() -> None:
    from mbokk.donnees.experiences import duree_jours, taille_par_groupe
    n = taille_par_groupe(0.85, 0.88)
    assert 1_900 < n < 2_200                     # ordre de grandeur classique
    assert taille_par_groupe(0.85, 0.90) < n < taille_par_groupe(0.85, 0.87)
    assert duree_jours(n, 400) == 11
    with pytest.raises(ValueError):
        taille_par_groupe(0.5, 0.5)
