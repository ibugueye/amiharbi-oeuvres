"""Routes des cercles de tontine."""
from datetime import date
from typing import Any, NoReturn

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientConfirme, ClientId
from mbokk.portefeuilles.api import OperationRefusee
from mbokk.tontine.service import Tontines

routeur = APIRouter(prefix="/v1/cercles", tags=["tontine"])


def _service(requete: Request) -> Tontines:
    service: Tontines = requete.app.state.tontines
    return service


def _refus(e: OperationRefusee) -> NoReturn:
    statut = {"cercle_inconnu": 404, "pas_membre": 403, "pas_presidente": 403}.get(e.code, 422)
    raise HTTPException(statut, {"code": e.code, "message": e.message})


class Creation(BaseModel):
    nom: str = Field(min_length=1, max_length=80)
    cotisation: int = Field(gt=0)
    periodicite_jours: int = Field(ge=1, le=92)
    taille: int = Field(ge=2, le=50)
    mode_ordre: str = "tirage"


class Ajout(BaseModel):
    telephone: str


class Demarrage(BaseModel):
    debut: date
    ordre: list[str] | None = None


@routeur.post("", status_code=201)
def creer(corps: Creation, requete: Request, client: ClientId) -> dict[str, object]:
    try:
        return {"id": _service(requete).creer(client, **corps.model_dump())}
    except OperationRefusee as e:
        _refus(e)


@routeur.post("/{cid}/membres", status_code=201)
def ajouter(cid: str, corps: Ajout, requete: Request, client: ClientId) -> dict[str, object]:
    try:
        return {"membre": _service(requete).ajouter(cid, client, corps.telephone)}
    except OperationRefusee as e:
        _refus(e)


@routeur.post("/{cid}/demarrage")
def demarrer(cid: str, corps: Demarrage, requete: Request, client: ClientId) -> dict[str, object]:
    s = _service(requete)
    try:
        ordre = s.demarrer(cid, client, corps.debut, ordre=corps.ordre)
    except OperationRefusee as e:
        _refus(e)
    return {"ordre": ordre, "graine": s.cercle(cid)["graine"]}


@routeur.post("/{cid}/cotisations", status_code=201)
def cotiser(cid: str, requete: Request, client: ClientConfirme) -> dict[str, Any]:
    try:
        return _service(requete).cotiser(cid, client)
    except OperationRefusee as e:
        _refus(e)


@routeur.get("/{cid}")
def tableau(cid: str, requete: Request, client: ClientId) -> dict[str, object]:
    s = _service(requete)
    try:
        tours = s.tableau(cid, client)
        c = s.cercle(cid)
    except OperationRefusee as e:
        _refus(e)
    return {"nom": c["nom"], "cotisation": c["cotisation"], "graine": c["graine"],
            "statut": c["statut"], "tours": tours}
