"""Routes des paiements marchands et des avances."""
from typing import Annotated, Any, NoReturn

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientConfirme, ClientId
from mbokk.avances.service import Avances
from mbokk.portefeuilles.api import OperationRefusee

routeur = APIRouter(prefix="/v1", tags=["avances"])
Cle = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


def _service(requete: Request) -> Avances:
    service: Avances = requete.app.state.avances
    return service


def _refus(e: OperationRefusee) -> NoReturn:
    raise HTTPException(404 if e.code == "destinataire_inconnu" else 422,
                        {"code": e.code, "message": e.message})


class Paiement(BaseModel):
    commercant: str = Field(min_length=6, max_length=20)
    montant: int = Field(gt=0)


class Acceptation(BaseModel):
    montant: int = Field(gt=0)


@routeur.post("/paiements-marchands", status_code=201)
def payer(corps: Paiement, requete: Request, client: ClientConfirme, cle: Cle) -> dict[str, Any]:
    try:
        r = _service(requete).encaisser(client, corps.commercant, corps.montant, cle)
    except OperationRefusee as e:
        _refus(e)
    return {"montant": r["montant"], "ecriture": r["ecriture"]}   # le payeur ne voit que cela


@routeur.get("/avances/offre")
def offre(requete: Request, client: ClientId) -> dict[str, Any]:
    o = _service(requete).offre(client)
    return {"montant": o.montant, "cout_estime": o.cout_estime, "taux": str(o.taux),
            "raisons": list(o.raisons)}


@routeur.post("/avances", status_code=201)
def accepter(corps: Acceptation, requete: Request, client: ClientConfirme) -> dict[str, Any]:
    try:
        return _service(requete).accepter(client, corps.montant)
    except OperationRefusee as e:
        _refus(e)


@routeur.get("/avances/en-cours")
def en_cours(requete: Request, client: ClientId) -> dict[str, Any]:
    a = _service(requete).avance_en_cours(client)
    if a is None:
        raise HTTPException(404, {"code": "aucune_avance", "message": "Aucune avance en cours"})
    return {k: str(v) if k in ("taux", "echeance") else v for k, v in a.items()}
