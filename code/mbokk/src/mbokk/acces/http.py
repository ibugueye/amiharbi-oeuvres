"""Authentification des requêtes HTTP, et routes d'enregistrement des appareils.

Chaque route des autres domaines déclare qui peut l'appeler :
- Appelant : une requête signée par un appareil enregistré ;
- ClientConfirme : en plus, le code secret, pour toute opération qui débite de l'argent.

Le mode simplifié (en-tête X-Client) n'existe que pour les tests et la démonstration ;
il est désactivé par défaut et ne doit jamais l'être en production."""
import base64
from dataclasses import dataclass
from typing import Annotated, NoReturn

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from mbokk.acces.service import Acces
from mbokk.portefeuilles.api import OperationRefusee


@dataclass(frozen=True)
class Appel:
    client: str
    appareil: str | None


def _acces(requete: Request) -> Acces:
    service: Acces = requete.app.state.acces
    return service


INTERDITS = {"code_faux", "code_bloque", "code_non_defini", "appareil_en_quarantaine"}


def _refus(e: OperationRefusee) -> NoReturn:
    statut = 401 if e.code == "non_authentifie" else 403 if e.code in INTERDITS else 422
    raise HTTPException(statut, {"code": e.code, "message": e.message})


async def appelant(requete: Request) -> Appel:
    h = requete.headers
    if requete.app.state.reglages.auth_simplifiee and "x-client" in h:
        return Appel(h["x-client"], None)
    try:
        aid, horodatage = h["x-appareil"], int(h["x-horodatage"])
        nonce, signature = h["x-nonce"], h["x-signature"]
    except (KeyError, ValueError):
        raise HTTPException(401, {"code": "non_authentifie",
                                  "message": "Requête non authentifiée"}) from None
    chemin = requete.url.path + (f"?{requete.url.query}" if requete.url.query else "")
    try:
        client, appareil = _acces(requete).authentifier(
            aid, requete.method, chemin, horodatage, nonce, await requete.body(), signature)
    except OperationRefusee as e:
        _refus(e)
    return Appel(client, appareil)


async def client_appelant(appel: Annotated[Appel, Depends(appelant)]) -> str:
    return appel.client


async def client_confirme(requete: Request, appel: Annotated[Appel, Depends(appelant)],
                          code: Annotated[str | None, Header(alias="X-Code-Secret")] = None,
                          ) -> str:
    if appel.appareil is None and code is None:
        return appel.client                      # mode simplifié des tests, sans code
    try:
        _acces(requete).confirmer_operation(appel.client, appel.appareil, code or "")
    except OperationRefusee as e:
        _refus(e)
    return appel.client


ClientId = Annotated[str, Depends(client_appelant)]
ClientConfirme = Annotated[str, Depends(client_confirme)]

routeur = APIRouter(prefix="/v1/acces", tags=["accès"])


class DemandeCode(BaseModel):
    telephone: str = Field(min_length=6, max_length=20)


class Enregistrement(BaseModel):
    telephone: str = Field(min_length=6, max_length=20)
    code: str = Field(min_length=6, max_length=6)
    nom: str = Field(min_length=1, max_length=60)


class NouveauCode(BaseModel):
    code: str = Field(min_length=4, max_length=6)


@routeur.post("/code-sms", status_code=202)
def demander_code(corps: DemandeCode, requete: Request) -> dict[str, str]:
    try:
        _acces(requete).demander_code_sms(corps.telephone)
    except OperationRefusee as e:
        if e.code != "destinataire_inconnu":
            _refus(e)
    # Même réponse que le numéro soit client ou non : on ne révèle pas qui est client.
    return {"message": "Si ce numéro a un compte Mbokk, un code vient d'être envoyé"}


@routeur.post("/appareils", status_code=201)
def enregistrer(corps: Enregistrement, requete: Request) -> dict[str, str]:
    try:
        aid, cle = _acces(requete).enregistrer_appareil(corps.telephone, corps.code, corps.nom)
    except OperationRefusee as e:
        _refus(e)
    # La clé n'est transmise qu'une fois ; l'application la range dans le coffre du téléphone.
    return {"appareil": aid, "cle": base64.b64encode(cle).decode()}


@routeur.put("/code-secret", status_code=204)
def definir_code(corps: NouveauCode, requete: Request,
                 appel: Annotated[Appel, Depends(appelant)],
                 ancien: Annotated[str | None, Header(alias="X-Code-Secret")] = None) -> None:
    acces = _acces(requete)
    with acces.reserve.connection() as cx:
        existe = cx.execute("SELECT 1 FROM codes_secrets WHERE client = %s",
                            (appel.client,)).fetchone()
    try:
        if existe:                              # changer de code demande l'ancien
            acces.verifier_code(appel.client, ancien or "")
        acces.definir_code(appel.client, corps.code)
    except OperationRefusee as e:
        _refus(e)
