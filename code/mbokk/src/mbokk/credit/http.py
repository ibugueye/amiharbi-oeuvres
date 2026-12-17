"""Routes du crédit : une cliente demande, et sait pourquoi."""
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientId
from mbokk.credit.service import Credit
from mbokk.portefeuilles.api import OperationRefusee

routeur = APIRouter(prefix="/v1/credit", tags=["crédit"])


def _service(requete: Request) -> Credit:
    service: Credit = requete.app.state.credit
    return service


class Demande(BaseModel):
    montant: int = Field(gt=0, le=1_000_000)


@routeur.post("/demandes", status_code=201)
def demander(corps: Demande, requete: Request, client: ClientId) -> dict[str, Any]:
    try:
        d = _service(requete).demander(client, corps.montant, date.today())
    except OperationRefusee as e:
        raise HTTPException(503, {"code": e.code, "message": e.message}) from None
    # La cliente voit la décision et ses raisons, jamais le score brut ni la grille.
    return {"demande": d.demande, "decision": d.decision, "plafond": d.plafond,
            "raisons": d.raisons if d.decision != "acceptee" else []}


@routeur.get("/demandes")
def mes_demandes(requete: Request, client: ClientId) -> list[dict[str, Any]]:
    return _service(requete).demandes_de(client)
