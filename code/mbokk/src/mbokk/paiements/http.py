"""Interface HTTP des paiements externes, et réception des notifications des rails."""
from typing import Annotated, NoReturn

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientConfirme, ClientId
from mbokk.paiements.service import Paiements
from mbokk.portefeuilles.api import OperationRefusee

routeur = APIRouter(tags=["paiements"])


def _service(requete: Request) -> Paiements:
    service: Paiements = requete.app.state.paiements
    return service


def _refus(e: OperationRefusee) -> NoReturn:
    statut = {"paiement_introuvable": 404, "signature_invalide": 401}.get(e.code, 422)
    raise HTTPException(statut, {"code": e.code, "message": e.message})


class DemandeDevis(BaseModel):
    rail: str
    beneficiaire: str = Field(min_length=6, max_length=40)
    nom: str = Field(min_length=1, max_length=100)
    montant: int = Field(gt=0)


class Emission(BaseModel):
    jeton: str = Field(min_length=10, max_length=4000)
    accepte_risque: bool = False


@routeur.post("/v1/paiements/devis")
def devis(corps: DemandeDevis, requete: Request, client: ClientId) -> dict[str, object]:
    try:
        d, jeton = _service(requete).devis(client, corps.rail, corps.beneficiaire, corps.nom,
                                           corps.montant)
    except OperationRefusee as e:
        _refus(e)
    return {**{k: d[k] for k in ("montant", "frais", "total", "correspondance", "nom_connu",
                                 "expire_le")}, "jeton": jeton}


@routeur.post("/v1/paiements", status_code=202)
def emettre(corps: Emission, requete: Request, client: ClientConfirme) -> dict[str, object]:
    """202 : la demande est acceptée ; l'état dit où en est le paiement."""
    s = _service(requete)
    try:
        d_id = s.emettre(client, corps.jeton, corps.accepte_risque)
    except OperationRefusee as e:
        _refus(e)
    return {"etat": d_id}


@routeur.get("/v1/paiements/{pid}")
def consulter(pid: str, requete: Request, client: ClientId) -> dict[str, object]:
    try:
        p = _service(requete).etat(pid)
    except OperationRefusee as e:
        _refus(e)
    if p["client"] != client:
        raise HTTPException(404, {"code": "paiement_introuvable", "message": "Introuvable"})
    return {k: p[k] for k in ("id", "rail", "montant", "frais", "etat", "motif")}


@routeur.post("/interne/rails/{rail}/notifications")
async def notification(rail: str, requete: Request,
                       signature: Annotated[str, Header(alias="X-Signature")]) -> dict[str, object]:
    corps = await requete.body()
    try:
        return _service(requete).recevoir(rail, corps, signature)
    except OperationRefusee as e:
        _refus(e)
