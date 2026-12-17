"""Le modèle du business plan : identités comptables et comportements attendus."""
from dataclasses import replace

import pytest

from mbokk.plan.modele import (
    SENEGAL,
    Hypotheses,
    actifs_cible,
    projeter,
    scenarios,
    sensibilite,
    synthese,
)


@pytest.fixture(scope="module")
def central() -> tuple[Hypotheses, object]:
    h = Hypotheses()
    return h, projeter(h)


def test_identites(central: tuple[Hypotheses, object]) -> None:
    h, p = central
    revenus = p.filter(like="rev_").sum(axis=1) + p["cession_emetteur"]
    couts = p.filter(regex="^(var_|fixe_)").sum(axis=1)
    assert (abs(revenus - p["revenus"]) < 1e-3).all()
    assert (abs(couts - p["couts"]) < 1e-3).all()
    assert (abs(p["revenus"] - p["couts"] - p["resultat"]) < 1e-3).all()
    tresorerie = h.tresorerie_initiale + (p["resultat"] - p["capital_immobilise"]).cumsum()
    assert (abs(tresorerie - p["tresorerie"]) < 1e-3).all()
    assert p["capital_immobilise"].sum() == h.capital_reglementaire


def test_courbe_en_s() -> None:
    assert actifs_cible(SENEGAL, 0) == 0
    assert actifs_cible(SENEGAL, SENEGAL.milieu) == pytest.approx(SENEGAL.actifs_max / 2)
    assert actifs_cible(SENEGAL, 200) == pytest.approx(SENEGAL.actifs_max, rel=1e-3)


def test_cellules_ouvertes_a_leur_date(central: tuple[Hypotheses, object]) -> None:
    _, p = central
    assert p.loc[9, "fixe_cellules"] == 15_000_000            # Sénégal seul
    assert p.loc[10, "fixe_cellules"] == 30_000_000           # + Europe
    assert p.loc[25, "fixe_cellules"] == 45_000_000           # + CEMAC
    assert p.loc[9, "rev_diaspora"] == 0 and p.loc[12, "rev_diaspora"] > 0


def test_agrement_rend_la_marge(central: tuple[Hypotheses, object]) -> None:
    h, p = central
    assert p.loc[h.mois_agrement_eme - 1, "cession_emetteur"] < 0
    assert p.loc[h.mois_agrement_eme, "cession_emetteur"] == 0
    tard = synthese(projeter(replace(h, mois_agrement_eme=30)), h)
    assert tard.besoin_financement > synthese(p, h).besoin_financement


def test_scenarios_ordonnes() -> None:
    s = {k: synthese(projeter(h), h) for k, h in scenarios().items()}
    assert s["prudent"].resultat_annee[-1] < s["central"].resultat_annee[-1] \
        < s["ambitieux"].resultat_annee[-1]
    assert s["prudent"].besoin_financement > s["central"].besoin_financement \
        > s["ambitieux"].besoin_financement


def test_central_equilibre_et_besoin(central: tuple[Hypotheses, object]) -> None:
    h, p = central
    s = synthese(p, h)
    assert s.mois_equilibre is not None and 36 <= s.mois_equilibre <= 60
    assert 1e9 < s.besoin_financement < 10e9
    assert 1_500_000 < s.actives_fin < 1_900_000                # dimensionnement du chapitre 4


def test_sensibilite_signes() -> None:
    t = sensibilite(Hypotheses()).set_index("hypothese")
    assert t.loc["cac", "plus"] < 0 < t.loc["cac", "moins"]
    assert t.loc["commission_marchande", "plus"] > 0


def test_etats_annuels(central: tuple[Hypotheses, object]) -> None:
    from mbokk.plan.modele import etats_annuels
    h, p = central
    e = etats_annuels(p)
    assert list(e.index) == [1, 2, 3, 4, 5]
    assert abs(e["revenus"].sum() - p["revenus"].sum()) < 1
    assert ((e["revenus"] - e["couts_variables"] - e["couts_fixes"] - e["resultat"]).abs()
            < 1).all()
    assert e.loc[5, "tresorerie_fin"] == p.loc[60, "tresorerie"]


def test_resultat_par_cellule(central: tuple[Hypotheses, object]) -> None:
    from mbokk.plan.modele import resultat_par_cellule
    h, p = central
    r = resultat_par_cellule(p, h)
    annee5 = p.loc[49:60]
    assert abs(r["revenus"].sum() - annee5["revenus"].sum()) < 1      # plus de cession en an 5
    assert abs(r["resultat"].sum() - annee5["resultat"].sum()) < 1    # tout est réparti
    assert r.loc["Europe (diaspora)", "resultat"] > 0


def test_monte_carlo_reproductible() -> None:
    from mbokk.plan.modele import monte_carlo
    a, b = monte_carlo(tirages=30), monte_carlo(tirages=30)
    assert a.equals(b)
    assert a["besoin"].min() > 0 and a["besoin"].std() > 0


def test_economie_au_plateau() -> None:
    from mbokk.plan.modele import economie_au_plateau
    h = Hypotheses()
    sn = economie_au_plateau("sn", h)
    cm = economie_au_plateau("cm", h)
    assert sn["resultat_mensuel"] > 0 > cm["resultat_mensuel"]
    plus_de_paiements = replace(h, cellules=tuple(
        replace(c, paiements_marchands=4.0) if c.code == "cm" else c for c in h.cellules))
    assert economie_au_plateau("cm", plus_de_paiements)["resultat_mensuel"] > 0
    with pytest.raises(ValueError):
        economie_au_plateau("ci", h)
