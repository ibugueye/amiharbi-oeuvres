"""Fraude : contrôle en temps réel, dossier d'alerte, variables et détection."""
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
from psycopg_pool import ConnectionPool

from mbokk.fraude.api import Alertes, Contexte, controler_envoi
from mbokk.grand_livre.api import GrandLivre
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles

ORDINAIRE = Contexte(montant=5_000, solde_avant=40_000, destinataire_nouveau=False,
                     envois_derniere_heure=1, plus_gros_envoi_90j=10_000,
                     appareil_age_heures=2_000, destinataire_signale=False, heure=11)


def ctx(**k: object) -> Contexte:
    return Contexte(**{**ORDINAIRE.__dict__, **k})  # type: ignore[arg-type]


def test_envoi_ordinaire_autorise() -> None:
    assert controler_envoi(ORDINAIRE).action == "autoriser"
    # Un gros envoi vers un proche connu : rien d'anormal.
    assert controler_envoi(ctx(montant=38_000)).action == "autoriser"


def test_prise_de_controle() -> None:
    vol = ctx(montant=38_000, destinataire_nouveau=True)
    assert controler_envoi(vol).action == "confirmer"
    v = controler_envoi(ctx(montant=38_000, destinataire_nouveau=True, appareil_age_heures=80))
    assert v.action == "retenir" and "nouveau destinataire" in v.raisons[0]


def test_nuit_rafale_et_destinataire_signale() -> None:
    assert controler_envoi(ctx(montant=60_000, solde_avant=500_000, destinataire_nouveau=True,
                               heure=3)).action == "confirmer"
    assert controler_envoi(ctx(montant=60_000, solde_avant=500_000, destinataire_nouveau=True,
                               heure=14)).action == "autoriser"
    assert controler_envoi(ctx(envois_derniere_heure=6)).action == "retenir"
    v = controler_envoi(ctx(destinataire_signale=True))
    assert v.action == "retenir" and v.raisons == ["destinataire sous surveillance"]


class Horloge:
    def __init__(self) -> None:
        self.t = datetime(2027, 6, 1, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t


@pytest.fixture
def dossier(reserve: ConnectionPool, livre: GrandLivre) -> tuple[Alertes, str, Horloge]:
    h = Horloge()
    awa = Portefeuilles(reserve, livre, b"s").ouvrir("770000001", "Awa").id
    return Alertes(reserve, horloge=h), awa, h


def test_une_alerte_en_cours_par_client(dossier: tuple[Alertes, str, Horloge]) -> None:
    al, awa, _ = dossier
    a = al.ouvrir(awa, "regle:compte_de_passage", 1.0, {"expediteurs_2j": 31})
    assert al.ouvrir(awa, "modele:isolement", 0.71, {}) == a
    assert [e for e, _, _ in al.dossier(a)] == ["ouverte", "complement"]


def test_parcours_jusqu_a_la_declaration(dossier: tuple[Alertes, str, Horloge],
                                         reserve: ConnectionPool) -> None:
    al, awa, _ = dossier
    a = al.ouvrir(awa, "regle:compte_de_passage", 1.0, {}, gravite="haute")
    al.prendre(a, "ndeye.analyste")
    with pytest.raises(OperationRefusee) as e:
        al.classer(a, "ndeye.analyste", "  ")
    assert e.value.code == "motif_obligatoire"
    al.proposer_declaration(a, "ndeye.analyste", "31 expéditeurs inconnus, tout ressorti")
    with pytest.raises(OperationRefusee) as e:
        al.valider_declaration(a, "ndeye.analyste", "d'accord avec moi-même")
    assert e.value.code == "quatre_yeux"
    al.valider_declaration(a, "mareme.conformite", "Soupçon fondé, déclaration à la CENTIF")
    with pytest.raises(OperationRefusee):
        al.classer(a, "ndeye.analyste", "trop tard")
    assert [e for e, _, _ in al.dossier(a)] == ["ouverte", "en_analyse", "a_valider", "declaree"]
    assert al.etiquettes()[0][2] == 1
    # Le client peut faire l'objet d'une nouvelle alerte une fois le dossier clos.
    assert al.ouvrir(awa, "modele:supervise", 0.9, {}) != a
    with reserve.connection() as cx:
        types = [t for (t,) in cx.execute("SELECT type FROM evenements WHERE agregat = 'alerte' "
                                          "ORDER BY id").fetchall()]
    assert types[:4] == ["alerte.ouverte", "alerte.en_analyse", "alerte.a_valider",
                         "alerte.declaree"]


def test_alertes_en_retard(dossier: tuple[Alertes, str, Horloge]) -> None:
    al, awa, h = dossier
    a = al.ouvrir(awa, "regle:fractionnement", 1.0, {}, gravite="haute")
    assert al.en_retard() == []
    h.t += timedelta(hours=25)
    assert al.en_retard() == [a]
    al.prendre(a, "ndeye.analyste")
    al.classer(a, "ndeye.analyste", "Recettes d'une semaine de fête, justificatifs fournis")
    assert al.en_retard() == [] and al.etiquettes()[0][2] == 0


# -- Détection sur données synthétiques -----------------------------------------------------
@pytest.fixture(scope="module")
def jeu() -> dict[str, pd.DataFrame]:
    from mbokk.donnees.synthetiques import Generateur, Parametres
    from mbokk.fraude.variables import etiqueter, variables_jour
    t = Generateur(Parametres(nb_clients=1_500, nb_comptes_de_passage=15, nb_fractionneurs=10,
                              nb_prises_de_controle=15, nb_passages_discrets=15)).tout()
    x = variables_jour(t["operations"], t["clients"])
    return {"x": x, "y": etiqueter(x, t["fraude"]).to_frame("y"), "fraude": t["fraude"]}


def test_variables_d_un_compte_de_passage(jeu: dict[str, pd.DataFrame]) -> None:
    x, f = jeu["x"], jeu["fraude"]
    cas = f[f["scenario"] == "compte_de_passage"].iloc[0]
    lignes = x[(x["client"] == cas["client"]) & (x["jour"] >= pd.Timestamp(cas["debut"]))
               & (x["jour"] <= pd.Timestamp(cas["debut"]) + pd.Timedelta(days=2))]
    assert lignes["nouveaux_expediteurs_2j"].max() >= 5
    assert lignes["part_ressortie_2j"].max() >= 0.9


def test_les_regles_ne_voient_que_ce_qu_elles_connaissent(jeu: dict[str, pd.DataFrame]) -> None:
    from mbokk.fraude.detection import alertes, evaluer, score_regles
    x, f = jeu["x"], jeu["fraude"]
    a = alertes(x, score_regles(x), par_jour=100, minimum=0.5)
    connus = f[f["scenario"].isin(["compte_de_passage", "fractionnement"])]
    assert evaluer(a, connus)["rappel"] >= 0.9
    assert evaluer(a, f[f["scenario"] == "prise_de_controle"])["rappel"] <= 0.1


def test_la_foret_d_isolement_trouve_l_inconnu(jeu: dict[str, pd.DataFrame]) -> None:
    from mbokk.fraude.detection import alertes, evaluer, isolement, score_isolement
    x, f = jeu["x"], jeu["fraude"]
    s = score_isolement(isolement(x), x)
    a = alertes(x, s, par_jour=2)
    assert evaluer(a, f[f["scenario"] == "prise_de_controle"])["rappel"] >= 0.5
