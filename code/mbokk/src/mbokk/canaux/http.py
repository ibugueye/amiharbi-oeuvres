"""Route appelée par la passerelle USSD de l'opérateur.

En production : liaison privée avec l'opérateur, adresses autorisées, et journaux qui
n'enregistrent JAMAIS le champ « text », puisqu'il contient le code secret."""
from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import PlainTextResponse

from mbokk.canaux.ussd import MenuUssd

routeur = APIRouter(tags=["canaux"])


@routeur.post("/interne/ussd", response_class=PlainTextResponse)
def ussd(requete: Request, sessionId: Annotated[str, Form()],  # noqa: N803
         phoneNumber: Annotated[str, Form()],  # noqa: N803
         text: Annotated[str, Form()] = "") -> str:
    menu: MenuUssd = requete.app.state.ussd
    return menu.repondre(sessionId, phoneNumber, text)
