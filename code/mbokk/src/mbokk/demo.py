"""Démonstration locale : le prototype web branché sur la vraie API (conclusion du livre).

Activée seulement si MBOKK_DEMO=1. Elle sert une page qui joue l'application de Ndèye :
la page s'enregistre comme un appareil, signe chaque requête comme l'application mobile
(chapitre 14) et appelle les routes réelles. Les routes /demo/* préparent les personnages,
lisent la passerelle SMS simulée, règlent le rail simulé et montrent les coulisses.

Ces routes n'ont aucune authentification : elles ne doivent JAMAIS être activées ailleurs
que sur un poste de développement, avec une base de démonstration."""
from datetime import date
from importlib import resources
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from mbokk.acces.api import Acces
from mbokk.credit.api import Credit
from mbokk.grand_livre.api import GrandLivre, Ligne
from mbokk.paiements.api import Paiements
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles
from mbokk.tontine.api import Tontines

routeur = APIRouter(prefix="/demo", tags=["démonstration"], include_in_schema=False)

NDEYE = "771000001"
MOUSSA_BA = "+221781112233"          # client d'un autre réseau, connu du rail simulé
AGENT = ("770900001", "Boutique Castors")
PERSONNES = [(NDEYE, "Ndèye Diop"), ("771000002", "Aminata Sarr"), ("771000003", "Awa Fall"),
             ("771000004", "Khady Sow"), ("771000005", "Mariama Ba"),
             ("771000006", "Coumba Ndiaye")]
DEPOTS = {NDEYE: 85_000, "771000002": 40_000}
GRAINE = "7f3a9c21e04b5d18"
# Grille d'exemple du chapitre 16, marquée comme non validée : pour voir une décision motivée.
GRILLE_DEMO: dict[str, Any] = {"version": "demo-1", "base": 0, "variables": [
    {"nom": "jours_rentree", "bornes": [10, 30], "points": [150, 200, 250], "manquant": 140},
    {"nom": "tontine_part_retard", "bornes": [0.0, 0.2], "points": [370, 340, 290],
     "manquant": 330},
]}
SCENARIOS = {"normal": "", "muet": "delai", "muet_refus": "delai_refus"}


def _etat(requete: Request) -> Any:
    return requete.app.state


def _pf(requete: Request) -> Portefeuilles:
    pf: Portefeuilles = _etat(requete).portefeuilles
    return pf


def _cercle(requete: Request) -> str | None:
    pf, tontines = _pf(requete), _etat(requete).tontines
    try:
        ndeye = pf.par_telephone(NDEYE)
    except OperationRefusee:
        return None
    cercles = tontines.cercles_de(ndeye.id)
    return str(cercles[0]["id"]) if cercles else None


@routeur.get("", response_class=HTMLResponse)
def page() -> str:
    return resources.files("mbokk").joinpath("demo.html").read_text(encoding="utf-8")


@routeur.post("/preparer")
def preparer(requete: Request) -> dict[str, Any]:
    """Crée les personnages, leurs dépôts et le cercle. Sans effet s'ils existent déjà."""
    pf, livre = _pf(requete), _etat(requete).grand_livre
    tontines: Tontines = _etat(requete).tontines
    devise = _etat(requete).reglages.devise
    ids: dict[str, str] = {}
    try:
        agent = pf.par_telephone(AGENT[0])
    except OperationRefusee:
        agent = pf.ouvrir(AGENT[0], AGENT[1], agent=True)
        livre.passer("demo:float", "Achat de float par l'agent",
                     [Ligne(f"CANT-{devise}", debit=2_000_000),
                      Ligne(agent.compte, credit=2_000_000)])
    for tel, nom in PERSONNES:
        try:
            c = pf.par_telephone(tel)
        except OperationRefusee:
            c = pf.ouvrir(tel, nom)
        ids[tel] = c.id
        montant = DEPOTS.get(tel, 30_000)
        pf.deposer(agent.id, tel, montant, f"demo-initial-{tel}")
    cid = _cercle(requete)
    if cid is None:
        awa = ids["771000003"]
        cid = tontines.creer(awa, "Vendeuses de Castors", 10_000, 7, 5)
        for tel in (NDEYE, "771000004", "771000005", "771000006"):
            tontines.ajouter(cid, awa, tel)
        tontines.demarrer(cid, awa, date.today(), graine=GRAINE)
        for tel in ("771000003", "771000004"):
            tontines.cotiser(cid, ids[tel])
    rail = _etat(requete).paiements.rails["PISPI"].rail
    rail.comptes[MOUSSA_BA] = "Moussa Ba"
    credit: Credit = _etat(requete).credit
    with _etat(requete).reserve.connection() as cx:
        deja = cx.execute("SELECT 1 FROM grilles_score WHERE version = 'demo-1'").fetchone()
    if deja is None:
        credit.installer_grille(GRILLE_DEMO, "Démonstration : grille d'exemple non validée")
        credit.activer("demo-1")
    return {"ndeye": NDEYE, "cercle": cid, "noms": {ids[t]: n for t, n in PERSONNES},
            "moussa": MOUSSA_BA}


@routeur.get("/sms/{telephone}")
def dernier_sms(telephone: str, requete: Request) -> dict[str, str]:
    """La passerelle SMS simulée : ce que la cliente lirait sur son téléphone."""
    acces: Acces = _etat(requete).acces
    try:
        tel = _pf(requete).par_telephone(telephone).telephone
    except OperationRefusee:
        raise HTTPException(404, "inconnu") from None
    textes = acces.sms_envoyes(tel)
    return {"texte": textes[-1] if textes else ""}


@routeur.post("/rail/{scenario}")
def regler_rail(scenario: str, requete: Request) -> dict[str, str]:
    """Règle le comportement du rail simulé pour Moussa Ba : répond, muet, muet puis refus."""
    if scenario not in SCENARIOS:
        raise HTTPException(422, "scénario inconnu")
    rail = _etat(requete).paiements.rails["PISPI"].rail
    rail.scenarios[MOUSSA_BA] = SCENARIOS[scenario]
    return {"scenario": scenario}


@routeur.post("/relancer/{pid}")
def relancer(pid: str, requete: Request) -> dict[str, str]:
    """Ce que fait le travailleur : interroger le rail une fois de plus (chapitre 11)."""
    paiements: Paiements = _etat(requete).paiements
    try:
        return {"etat": paiements.avancer(pid, forcer=True)}
    except OperationRefusee as e:
        raise HTTPException(404, e.message) from None


@routeur.post("/autres-cotisent")
def autres_cotisent(requete: Request) -> dict[str, Any]:
    """Les autres membres paient le tour ouvert (elles n'ont pas de téléphone dans la démo)."""
    tontines: Tontines = _etat(requete).tontines
    pf = _pf(requete)
    cid = _cercle(requete)
    if cid is None:
        raise HTTPException(409, "Préparez d'abord la démonstration")
    ndeye = pf.par_telephone(NDEYE).id
    ouvert = next((t for t in tontines.tableau(cid, ndeye) if t["statut"] == "ouvert"), None)
    payees = []
    for membre in (ouvert or {}).get("manquants", []):
        if membre != ndeye:
            tontines.cotiser(cid, membre)
            payees.append(membre)
    return {"cotisantes": payees}


@routeur.get("/coulisses")
def coulisses(requete: Request) -> dict[str, Any]:
    """Lecture seule : soldes, dernières écritures et événements, tels qu'en base."""
    livre: GrandLivre = _etat(requete).grand_livre
    pf = _pf(requete)
    devise = _etat(requete).reglages.devise
    comptes: dict[str, str] = {}
    noms: dict[str, str] = {}
    for tel, nom in [*PERSONNES, AGENT]:
        try:
            noms[pf.par_telephone(tel).compte] = f"Portefeuille de {nom.split()[0]}" \
                if tel != AGENT[0] else f"Float de l'agent {nom}"
        except OperationRefusee:
            pass
    comptes |= dict(list(noms.items())[:2])
    cid = _cercle(requete)
    if cid:
        comptes[f"SEQ-{cid}"] = "Séquestre du cercle"
    comptes |= {f"FRAIS-{devise}": "Frais Mbokk",
                f"TRANSIT-{devise}": "Paiements en transit",
                f"PISPI-{devise}": "Compensation PI-SPI",
                f"CANT-{devise}": "Banque de cantonnement"}
    soldes = [{"compte": c, "nom": n, "solde": livre.solde(c)} for c, n in comptes.items()]
    with _etat(requete).reserve.connection() as cx:
        ecritures = [{"id": i, "cle": k, "libelle": lib, "passee_le": p.isoformat(),
                      "lignes": []} for i, k, lib, p in cx.execute(
            "SELECT id, cle, libelle, horodatage FROM ecritures "
            "ORDER BY id DESC LIMIT 25")]
        par_id = {e["id"]: e for e in ecritures}
        if par_id:
            for eid, compte, debit, credit in cx.execute(
                    "SELECT ecriture_id, compte, debit, credit FROM lignes "
                    "WHERE ecriture_id = ANY(%s) ORDER BY id", (list(par_id),)):
                par_id[eid]["lignes"].append({"compte": noms.get(compte) or
                                              comptes.get(compte, compte),
                                              "montant": int(credit) - int(debit)})
        evenements = [{"id": i, "type": t, "le": c.isoformat()} for i, t, c in cx.execute(
            "SELECT id, type, cree_le FROM evenements ORDER BY id DESC LIMIT 15")]
    return {"soldes": soldes, "ecritures": ecritures, "evenements": evenements}
