"""Back-office : droits, journal, quatre yeux, restitution et clôture."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.backoffice.api import Backoffice, couverture, equilibre, totaux
from mbokk.backoffice.finance import CompteSansPoste, poste
from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.portefeuilles.api import Client, OperationRefusee, Portefeuilles
from mbokk.reglages import Reglages


class Horloge:
    def __init__(self) -> None:
        self.t = datetime(2027, 6, 1, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t


@pytest.fixture
def bo(reserve: ConnectionPool) -> tuple[Backoffice, Client, Client, Horloge]:
    livre = GrandLivre(reserve)
    livre.ouvrir_compte("CANT-XOF", "Banque de cantonnement", "XOF", "actif")
    livre.ouvrir_compte("FRAIS-XOF", "Frais encaissés", "XOF", "produit")
    pf = Portefeuilles(reserve, livre, b"s")
    awa, modou = pf.ouvrir("771111111", "Awa Ndiaye"), pf.ouvrir("772222222", "Modou Diop")
    livre.passer("depot:1", "Dépôt", [Ligne("CANT-XOF", debit=50_000),
                                      Ligne(awa.compte, credit=50_000)])
    h = Horloge()
    b = Backoffice(reserve, livre, pf, horloge=h)
    for oid, nom, role in [("binta", "Binta Fall", "conseiller"),
                           ("ousmane", "Ousmane Sy", "superviseur"),
                           ("rokhaya", "Rokhaya Diallo", "superviseur"),
                           ("finance", "Direction financière", "finance"),
                           ("audit", "Cabinet d'audit", "auditeur"),
                           ("mareme", "Marème Faye", "conformite")]:
        b.creer_operateur(oid, nom, role)
    return b, awa, modou, h


def test_fiche_masquee_et_tracee(bo: tuple[Backoffice, Client, Client, Horloge]) -> None:
    b, awa, _, _ = bo
    f = b.fiche("binta", "77 111 11 11", "Appel de la cliente : solde")
    assert f["nom"] == "Awa N." and f["telephone"] == "+221 77 *** ** 11"
    assert f["solde"] == 50_000 and "alertes" not in f
    assert b.fiche("mareme", "771111111", "Contrôle KYC")["nom"] == "Awa Ndiaye"
    with pytest.raises(OperationRefusee) as e:
        b.fiche("binta", "771111111", " ")
    assert e.value.code == "motif_obligatoire"
    assert [a for _, a, _ in b.journal("audit", awa.id)] == ["consulter_client"] * 2
    with pytest.raises(OperationRefusee):
        b.journal("binta", awa.id)                    # un conseiller ne lit pas le journal


def test_droits_par_role(bo: tuple[Backoffice, Client, Client, Horloge]) -> None:
    b, awa, _, _ = bo
    b.suspendre("binta", awa.id, "Téléphone perdu, à la demande de la cliente")
    with pytest.raises(OperationRefusee) as e:
        b.reactiver("binta", awa.id, "Retrouvé")
    assert e.value.code == "interdit"
    b.reactiver("ousmane", awa.id, "Cliente venue en agence avec sa pièce")
    with pytest.raises(OperationRefusee):
        b.geste("finance", awa.id, 500, "pas son métier")


def test_geste_et_quatre_yeux(bo: tuple[Backoffice, Client, Client, Horloge]) -> None:
    b, awa, _, _ = bo
    assert b.geste("binta", awa.id, 1_500, "Frais prélevés deux fois")["etat"] == "executee"
    demande = b.geste("binta", awa.id, 15_000, "Envoi bloqué 3 jours par notre erreur")
    assert demande["etat"] == "en_attente"
    assert b.livre.solde(awa.compte) == 51_500         # rien n'est versé avant validation
    with pytest.raises(OperationRefusee):
        b.valider("binta", demande["validation"], "je me valide")   # pas le droit
    b.valider("ousmane", demande["validation"], "Incident confirmé par l'équipe technique")
    assert b.livre.solde(awa.compte) == 66_500
    with pytest.raises(OperationRefusee):
        b.valider("rokhaya", demande["validation"], "deux fois")
    d2 = b.geste("ousmane", awa.id, 25_000, "Dédommagement exceptionnel")
    with pytest.raises(OperationRefusee) as e:
        b.valider("ousmane", d2["validation"], "moi-même")
    assert e.value.code == "quatre_yeux"
    b.refuser("rokhaya", d2["validation"], "Hors barème, voir la direction")
    assert b.livre.solde(awa.compte) == 66_500


def test_restitution_avec_accord_du_destinataire(
        bo: tuple[Backoffice, Client, Client, Horloge]) -> None:
    b, awa, modou, h = bo
    envoi = b.livre.passer("envoi:1", "Envoi à Modou D.", [Ligne(awa.compte, debit=20_000),
                                                           Ligne(modou.compte, credit=20_000)])
    b.livre.passer("retrait:1", "Retrait", [Ligne(modou.compte, debit=12_000),
                                            Ligne("CANT-XOF", credit=12_000)])
    rid = b.ouvrir_restitution("binta", envoi.ecriture_id, "Erreur de numéro, appel de la cliente")
    with pytest.raises(OperationRefusee) as e:
        b.ouvrir_restitution("binta", envoi.ecriture_id, "encore")
    assert e.value.code == "deja_ouverte"
    assert b.restitutions_a_traiter(modou.id)[0]["expediteur"] == "Awa N."
    with pytest.raises(OperationRefusee) as e:
        b.accepter_restitution(modou.id, rid)             # il n'a plus que 8 000 F
    assert e.value.code == "solde_insuffisant"
    assert b.accepter_restitution(modou.id, rid, 8_000) == {"rendu": 8_000, "reste": 12_000}
    with pytest.raises(OperationRefusee):
        b.accepter_restitution(awa.id, rid)               # seul le destinataire agit
    with pytest.raises(OperationRefusee) as e:
        b.escalader("ousmane", rid, "Pas de nouvelles")
    assert e.value.code == "trop_tot"
    h.t += timedelta(days=8)
    b.escalader("ousmane", rid, "Reste 12 000 F, aucune réponse en 7 jours")
    assert b.livre.solde(awa.compte) == 38_000


def test_cloture_equilibree_et_couverture(bo: tuple[Backoffice, Client, Client, Horloge],
                                          reserve: ConnectionPool) -> None:
    b, awa, modou, _ = bo
    b.livre.passer("envoi:2", "Envoi", [Ligne(awa.compte, debit=10_000),
                                        Ligne(modou.compte, credit=9_900),
                                        Ligne("FRAIS-XOF", credit=100)])
    with reserve.connection() as cx:
        jour = cx.execute("SELECT (now() AT TIME ZONE 'Africa/Dakar')::date").fetchone()[0]
    b.livre.arreter(jour, maintenant=datetime.now(UTC) + timedelta(days=2))
    t = totaux(b.livre, jour)
    assert equilibre(t) == {"XOF": 0}
    postes = {x.poste: (x.debit, x.credit) for x in t}
    assert postes["Banque : compte de cantonnement"] == (50_000, 0)
    assert postes["Clientèle : portefeuilles de monnaie électronique"] == (0, 49_900)
    csv = b.cloture("finance", jour)
    assert csv.splitlines()[0].startswith("jour;version_correspondance")
    with pytest.raises(OperationRefusee):
        b.cloture("binta", jour)
    c = couverture(b.livre, jour, {"XOF": 49_000})[0]
    assert (c.encours_clientele, c.marge, c.suffisante) == (49_900, -900, False)
    assert couverture(b.livre, jour, {"XOF": 50_000})[0].suffisante


def test_tout_compte_a_un_poste() -> None:
    assert poste("CARTES-ATTENTE-XOF").startswith("Autorisations")
    assert poste("CARTES-XOF").startswith("Compte de règlement du réseau")
    with pytest.raises(CompteSansPoste):
        poste("NOUVEAU-XOF")


def test_route_restitution(reserve: ConnectionPool) -> None:
    gl = GrandLivre(reserve)
    gl.ouvrir_compte("CANT-XOF", "Banque", "XOF", "actif")
    gl.ouvrir_compte("FRAIS-XOF", "Frais", "XOF", "produit")
    with TestClient(creer_app(Reglages(url_base="inutile", auth_simplifiee=True),
                              reserve=reserve)) as http:
        st = http.app.state  # type: ignore[attr-defined]
        a = st.portefeuilles.ouvrir("771111111", "Awa")
        m = st.portefeuilles.ouvrir("772222222", "Modou")
        gl.passer("d", "Dépôt", [Ligne("CANT-XOF", debit=5_000), Ligne(a.compte, credit=5_000)])
        e = gl.passer("envoi:x", "Envoi", [Ligne(a.compte, debit=5_000),
                                           Ligne(m.compte, credit=5_000)])
        st.backoffice.creer_operateur("binta", "Binta", "conseiller")
        rid = st.backoffice.ouvrir_restitution("binta", e.ecriture_id, "Erreur de numéro")
        assert http.get("/v1/restitutions", headers={"X-Client": m.id}).json()[0]["montant"] \
            == 5_000
        r = http.post(f"/v1/restitutions/{rid}/accepter", json={}, headers={"X-Client": m.id})
        assert r.status_code == 200 and r.json() == {"rendu": 5_000, "reste": 0}
        assert gl.solde(a.compte) == 5_000



def test_fermeture_a_solde_nul_et_a_quatre_yeux(
        bo: tuple[Backoffice, Client, Client, Horloge]) -> None:
    b, awa, modou, _ = bo
    b.creer_operateur("coumba", "Coumba Sarr", "conformite")
    with pytest.raises(OperationRefusee) as e:
        b.demander_fermeture("mareme", awa.id, "Demande de la cliente")
    assert e.value.code == "solde_non_nul"                      # 50 000 F à lui rendre
    with pytest.raises(OperationRefusee):
        b.demander_fermeture("binta", modou.id, "Demande du client")    # pas son rôle
    v = b.demander_fermeture("mareme", modou.id, "Demande écrite du client, pièce vérifiée")
    with pytest.raises(OperationRefusee) as e:
        b.valider("mareme", v, "moi-même")
    assert e.value.code == "quatre_yeux"
    with pytest.raises(OperationRefusee):
        b.valider("ousmane", v, "un superviseur ne ferme pas")
    b.valider("coumba", v, "Vérifié : solde nul, aucune alerte ouverte")
    assert b.pf.client(modou.id).statut == "ferme"
