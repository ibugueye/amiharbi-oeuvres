"""Routes côté cliente : déposer une réclamation, suivre ses réclamations."""
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientId
from mbokk.conformite.reclamations import Reclamations
from mbokk.portefeuilles.api import OperationRefusee

routeur = APIRouter(prefix="/v1/reclamations", tags=["réclamations"])


def _service(requete: Request) -> Reclamations:
    service: Reclamations = requete.app.state.reclamations
    return service


class Depot(BaseModel):
    categorie: str = Field(max_length=30)
    description: str = Field(min_length=1, max_length=2_000)


@routeur.post("", status_code=201)
def deposer(corps: Depot, requete: Request, client: ClientId) -> dict[str, Any]:
    rid = _service(requete).enregistrer(client, "application", corps.categorie,
                                        corps.description)
    return _service(requete).de(client)[-1] | {"reclamation": rid}


@routeur.get("")
def mes_reclamations(requete: Request, client: ClientId) -> list[dict[str, Any]]:
    return _service(requete).de(client)


@routeur.post("/{rid}/contester", status_code=204)
def contester(rid: int, requete: Request, client: ClientId) -> None:
    try:
        _service(requete).contester(client, rid)
    except OperationRefusee as e:
        raise HTTPException(404, {"code": e.code, "message": e.message}) from None
