"""Routes des cartes : celles de la cliente, et celles qu'appelle le processeur."""
from typing import Any, NoReturn

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.api import ClientId
from mbokk.cartes.service import Cartes
from mbokk.portefeuilles.api import OperationRefusee

routeur = APIRouter(tags=["cartes"])


def _service(requete: Request) -> Cartes:
    service: Cartes = requete.app.state.cartes
    return service


def _refus(e: OperationRefusee) -> NoReturn:
    raise HTTPException(404 if e.code == "carte_inconnue" else 422,
                        {"code": e.code, "message": e.message})


class Reglage(BaseModel):
    statut: str | None = None
    en_ligne: bool | None = None
    etranger: bool | None = None
    plafond_jour: int | None = Field(default=None, gt=0)


@routeur.post("/v1/cartes", status_code=201)
def emettre(requete: Request, client: ClientId) -> dict[str, object]:
    try:
        c = _service(requete).emettre(client)
    except OperationRefusee as e:
        _refus(e)
    # Ni numéro complet, ni cryptogramme : l'application les affiche par le composant
    # sécurisé du processeur, sans qu'ils passent par les serveurs de Mbokk.
    return {"id": c.id, "derniers_chiffres": c.derniers_chiffres,
            "expire_fin": c.expire_fin.isoformat(), "plafond_jour": c.plafond_jour}


@routeur.patch("/v1/cartes/{cid}")
def regler(cid: str, corps: Reglage, requete: Request, client: ClientId) -> dict[str, object]:
    try:
        c = _service(requete).regler(client, cid, **corps.model_dump())
    except OperationRefusee as e:
        _refus(e)
    return {"id": c.id, "statut": c.statut, "en_ligne": c.en_ligne, "etranger": c.etranger,
            "plafond_jour": c.plafond_jour}


@routeur.post("/interne/processeur/autorisations")
def autoriser(message: dict[str, Any], requete: Request) -> dict[str, object]:
    """Appelée par le processeur ; doit répondre en quelques centaines de millisecondes.
    En production : liaison dédiée, authentifiée par certificat."""
    d = _service(requete).autoriser(message)
    return {"id": message["id"], "approuvee": d.approuvee, "motif": d.motif}
