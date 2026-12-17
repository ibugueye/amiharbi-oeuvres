"""Surveillance : contrôles du matin, rapprochement, indicateurs, alertes, métriques."""
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from mbokk.app import creer_app
from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.reglages import Reglages
from mbokk.surveillance.api import (
    LigneReleve,
    controles_du_matin,
    evaluer,
    importer,
    indicateurs_base,
    lire_camt053,
    rapprocher,
)
from mbokk.suspensions import actives

CAMT = b"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"><BkToCstmrStmt><Stmt>
 <Ntry><Amt Ccy="XOF">50000</Amt><CdtDbtInd>CRDT</CdtDbtInd><BookgDt><Dt>2027-06-01</Dt></BookgDt>
  <AcctSvcrRef>B-001</AcctSvcrRef>
  <NtryDtls><TxDtls><RmtInf><Ustrd>MBOKK/depot:1 achat de float</Ustrd></RmtInf></TxDtls></NtryDtls>
 </Ntry>
 <Ntry><Amt Ccy="XOF">2500</Amt><CdtDbtInd>DBIT</CdtDbtInd><BookgDt><Dt>2027-06-01</Dt></BookgDt>
  <AcctSvcrRef>B-002</AcctSvcrRef>
  <NtryDtls><TxDtls><RmtInf><Ustrd>FRAIS DE TENUE DE COMPTE</Ustrd></RmtInf></TxDtls></NtryDtls>
 </Ntry>
</Stmt></BkToCstmrStmt></Document>"""


def test_lire_un_releve_camt053() -> None:
    lignes = lire_camt053(CAMT)
    assert lignes == [
        LigneReleve(date(2027, 6, 1), "B-001", 50_000, "MBOKK/depot:1 achat de float"),
        LigneReleve(date(2027, 6, 1), "B-002", -2_500, "FRAIS DE TENUE DE COMPTE")]


def test_rapprochement_ecart_puis_regularisation(livre: GrandLivre,
                                                 reserve: ConnectionPool) -> None:
    livre.passer("depot:1", "Achat de float", [Ligne("CANT-XOF", debit=50_000),
                                               Ligne("W-AGENT-CASTORS", credit=50_000)])
    livre.passer("depot:2", "Achat de float", [Ligne("CANT-XOF", debit=20_000),
                                               Ligne("W-AGENT-CASTORS", credit=20_000)])
    with reserve.connection() as cx:
        jour = cx.execute("SELECT (now() AT TIME ZONE 'Africa/Dakar')::date").fetchone()[0]
        releve = [LigneReleve(jour, "B-001", 50_000, "MBOKK/depot:1 achat de float"),
                  LigneReleve(jour, "B-002", -2_500, "FRAIS DE TENUE DE COMPTE")]
        assert importer(cx, "CANT-XOF", releve) == 2
        assert importer(cx, "CANT-XOF", releve) == 0             # pas de doublon
        r = rapprocher(cx, "CANT-XOF", jour)
        assert r.apparies == 1
        assert len(r.decalages) == 1 and "depot:2" in r.decalages[0]   # arrivera demain
        assert len(r.ecarts) == 1 and "B-002" in r.ecarts[0]           # frais inconnus
        assert r.suspension is not None and len(actives(cx)) == 1
        # La finance enregistre les frais ; le rapprochement suivant les apparie.
        livre.passer("frais-banque:2027-06", "Frais bancaires", [
            Ligne("FRAIS-XOF", debit=2_500), Ligne("CANT-XOF", credit=2_500)])
        r2 = rapprocher(cx, "CANT-XOF", jour)
        assert r2.ecarts == [] and r2.apparies == 2 and r2.suspension is None
        # Deux jours plus tard, le dépôt 2 toujours absent devient un écart.
        r3 = rapprocher(cx, "CANT-XOF", jour + timedelta(days=2))
        assert any("depot:2" in e for e in r3.ecarts)
        assert len(actives(cx)) == 1                              # pas de seconde suspension


def test_controles_du_matin(livre: GrandLivre, reserve: ConnectionPool) -> None:
    livre.ouvrir_compte("TRANSIT-XOF", "Transit", "XOF", "passif")
    livre.passer("reserve:p1", "Envoi en cours", [Ligne("CANT-XOF", debit=7_000),
                                                  Ligne("TRANSIT-XOF", credit=7_000)])
    with reserve.connection() as cx:
        maintenant = datetime.now(UTC)
        assert controles_du_matin(cx, maintenant) == []
        codes = [a.code for a in controles_du_matin(cx, maintenant + timedelta(hours=30))]
        assert codes == ["transit_ancien"]
        cx.execute("INSERT INTO soldes_arretes(compte, jour, debits, credits) "
                   "VALUES ('W-AWA', '2027-01-01', 0, 1)")
        graves = [a for a in controles_du_matin(cx, maintenant) if a.gravite == "critique"]
        assert [a.code for a in graves] == ["arrete_faux"]


def test_indicateurs_et_alertes(livre: GrandLivre, reserve: ConnectionPool) -> None:
    from mbokk.suspensions import suspendre
    with reserve.connection() as cx:
        v = indicateurs_base(cx)
        assert v["sorties_suspendues"] == 0 and v["paiements_a_examiner_total"] == 0
        assert evaluer(v) == []
        suspendre(cx, "test", "rapprochement automatique")
        v = indicateurs_base(cx)
    d = evaluer({**v, "paiements_a_examiner_total": 3})
    assert [x.regle.nom for x in d] == ["sorties_suspendues", "paiements_inconnus"]
    assert d[0].regle.niveau == "page"            # les pages d'abord


def test_metriques_publiees(reserve: ConnectionPool) -> None:
    gl = GrandLivre(reserve)
    gl.ouvrir_compte("CANT-XOF", "Banque", "XOF", "actif")
    gl.ouvrir_compte("FRAIS-XOF", "Frais", "XOF", "produit")
    with TestClient(creer_app(Reglages(url_base="inutile", auth_simplifiee=True),
                              reserve=reserve)) as http:
        http.get("/sante")
        http.get("/v1/paiements/inexistant", headers={"X-Client": "personne"})
        texte = http.get("/metriques").text
    assert 'api_requetes_total{methode="GET",route="/sante",statut="200"} 1' in texte
    assert 'route="/v1/paiements/{pid}"' in texte                 # le modèle, pas l'adresse
    assert 'api_duree_secondes_bucket{route="/sante",le="+Inf"} 1' in texte
    assert "mbokk_sorties_suspendues 0" in texte


def test_identifiant_de_requete(reserve: ConnectionPool) -> None:
    import io
    import json
    import logging

    from mbokk.journal import FormatJSON

    gl = GrandLivre(reserve)
    gl.ouvrir_compte("CANT-XOF", "Banque", "XOF", "actif")
    gl.ouvrir_compte("FRAIS-XOF", "Frais", "XOF", "produit")
    tampon = io.StringIO()
    sortie = logging.StreamHandler(tampon)
    sortie.setFormatter(FormatJSON())
    with TestClient(creer_app(Reglages(url_base="inutile", auth_simplifiee=True),
                              reserve=reserve)) as http:
        logging.getLogger().addHandler(sortie)
        try:
            r = http.get("/sante", headers={"X-Requete-Id": "repartiteur-0042"})
            logging.getLogger("hors.requete").warning("après")
        finally:
            logging.getLogger().removeHandler(sortie)
        assert r.headers["X-Requete-Id"] == "repartiteur-0042"
        autre = http.get("/sante", headers={"X-Requete-Id": "<script>"}).headers["X-Requete-Id"]
        assert autre != "<script>" and len(autre) == 16          # remplacé, pas recopié
    lignes = [json.loads(x) for x in tampon.getvalue().splitlines()]
    assert "requete" not in lignes[-1]                             # hors requête : rien


def test_le_journal_porte_l_identifiant() -> None:
    import json
    import logging

    from mbokk.journal import FormatJSON, requete_id

    enr = logging.LogRecord("mbokk.paiements", logging.INFO, "", 0, "envoi refusé", None, None)
    jeton = requete_id.set("a1b2c3d4e5f60708")
    try:
        assert json.loads(FormatJSON().format(enr))["requete"] == "a1b2c3d4e5f60708"
    finally:
        requete_id.reset(jeton)
    assert "requete" not in json.loads(FormatJSON().format(enr))
