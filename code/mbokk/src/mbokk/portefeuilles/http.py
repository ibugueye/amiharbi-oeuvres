"""Interface HTTP publique des portefeuilles.

L'appelant est authentifié par le domaine accès (chapitre 14) : requête signée par un
appareil enregistré, et code secret pour les opérations qui débitent de l'argent."""
from typing import Annotated, NoReturn

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientConfirme, ClientId
from mbokk.portefeuilles.service import OperationRefusee, Portefeuilles

routeur = APIRouter(prefix="/v1", tags=["portefeuilles"])
Cle = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]

STATUTS = {"client_inconnu": 404, "destinataire_inconnu": 404, "retrait_introuvable": 404,
           "client_inactif": 403, "pas_agent": 403}


def _service(requete: Request) -> Portefeuilles:
    service: Portefeuilles = requete.app.state.portefeuilles
    return service


def _refus(e: OperationRefusee) -> NoReturn:
    raise HTTPException(STATUTS.get(e.code, 422), {"code": e.code, "message": e.message})


class Inscription(BaseModel):
    telephone: str = Field(min_length=6, max_length=20)
    nom: str = Field(min_length=1, max_length=100)


class DemandeMontant(BaseModel):
    telephone: str = Field(min_length=6, max_length=20)
    montant: int = Field(gt=0)


class Confirmation(BaseModel):
    jeton: str = Field(min_length=10, max_length=2000)


@routeur.post("/clients", status_code=201)
def inscrire(corps: Inscription, requete: Request) -> dict[str, object]:
    try:
        c = _service(requete).ouvrir(corps.telephone, corps.nom)
    except OperationRefusee as e:
        _refus(e)
    return {"id": c.id, "niveau": c.niveau}


@routeur.get("/moi")
def moi(requete: Request, client: ClientId) -> dict[str, object]:
    s = _service(requete)
    try:
        c = s.client(client)
        return {"id": c.id, "nom": c.nom, "niveau": c.niveau, "solde": s.solde(client)}
    except OperationRefusee as e:
        _refus(e)


@routeur.post("/envois/devis")
def devis(corps: DemandeMontant, requete: Request, client: ClientId) -> dict[str, object]:
    try:
        d, jeton = _service(requete).devis_envoi(client, corps.telephone, corps.montant)
    except OperationRefusee as e:
        _refus(e)
    return {"beneficiaire": d.nom_masque, "montant": d.montant, "frais": d.frais,
            "total": d.total, "expire_le": d.expire_le, "jeton": jeton}


@routeur.post("/envois", status_code=201)
def envoyer(corps: Confirmation, requete: Request, client: ClientConfirme) -> dict[str, object]:
    try:
        return {"ecriture": _service(requete).envoyer(client, corps.jeton)}
    except OperationRefusee as e:
        _refus(e)


@routeur.post("/agents/depots", status_code=201)
def deposer(corps: DemandeMontant, requete: Request, client: ClientConfirme,
            cle: Cle) -> dict[str, object]:
    try:
        return {"ecriture": _service(requete).deposer(client, corps.telephone,
                                                      corps.montant, cle)}
    except OperationRefusee as e:
        _refus(e)


@routeur.post("/agents/retraits", status_code=201)
def demander_retrait(corps: DemandeMontant, requete: Request,
                     client: ClientId) -> dict[str, object]:
    try:
        d = _service(requete).demander_retrait(client, corps.telephone, corps.montant)
    except OperationRefusee as e:
        _refus(e)
    return {"demande": d.id, "expire_le": d.expire_le.isoformat()}


@routeur.post("/retraits/{demande}/confirmation", status_code=201)
def confirmer_retrait(demande: str, requete: Request, client: ClientConfirme) -> dict[str, object]:
    try:
        return {"ecriture": _service(requete).confirmer_retrait(client, demande)}
    except OperationRefusee as e:
        _refus(e)


@routeur.get("/agents/journee")
def journee(requete: Request, client: ClientId) -> dict[str, int]:
    try:
        return _service(requete).journee_agent(client)
    except OperationRefusee as e:
        _refus(e)
