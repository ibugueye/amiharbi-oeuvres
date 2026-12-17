"""Routes côté cliente : les demandes de restitution qui la concernent.

Les outils des opérateurs ne sont pas exposés ici : ils vivent dans une application
interne séparée, derrière l'authentification de l'entreprise (chapitre 19)."""
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientConfirme, ClientId
from mbokk.backoffice.service import Backoffice
from mbokk.portefeuilles.api import OperationRefusee

routeur = APIRouter(prefix="/v1/restitutions", tags=["restitutions"])


def _service(requete: Request) -> Backoffice:
    service: Backoffice = requete.app.state.backoffice
    return service


class Acceptation(BaseModel):
    montant: int | None = Field(default=None, gt=0)


@routeur.get("")
def a_traiter(requete: Request, client: ClientId) -> list[dict[str, Any]]:
    return _service(requete).restitutions_a_traiter(client)


@routeur.post("/{rid}/accepter")
def accepter(rid: int, corps: Acceptation, requete: Request,
             client: ClientConfirme) -> dict[str, Any]:
    try:
        return _service(requete).accepter_restitution(client, rid, corps.montant)
    except OperationRefusee as e:
        raise HTTPException(404 if e.code == "restitution_inconnue" else 422,
                            {"code": e.code, "message": e.message}) from None


@routeur.post("/{rid}/refuser", status_code=204)
def refuser(rid: int, requete: Request, client: ClientId) -> None:
    try:
        _service(requete).refuser_restitution(client, rid)
    except OperationRefusee as e:
        raise HTTPException(404, {"code": e.code, "message": e.message}) from None
