"""Interface HTTP interne du grand livre.

En production, ces routes ne sont exposées qu'au réseau interne : les clients passent
par les domaines Portefeuilles ou Paiements (chapitre 10), jamais directement ici."""
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from mbokk.grand_livre.api import (
    CleDejaUtilisee,
    CompteInconnu,
    EcritureRefusee,
    GrandLivre,
    Ligne,
    SoldeInsuffisant,
)

routeur = APIRouter(prefix="/interne/grand-livre", tags=["grand livre"])


class LigneEntree(BaseModel):
    compte: str = Field(min_length=1, max_length=64)
    debit: int = Field(default=0, ge=0)
    credit: int = Field(default=0, ge=0)


class EcritureEntree(BaseModel):
    libelle: str = Field(min_length=1, max_length=200)
    lignes: list[LigneEntree] = Field(min_length=2, max_length=20)


def _livre(requete: Request) -> GrandLivre:
    livre: GrandLivre = requete.app.state.grand_livre
    return livre


@routeur.post("/ecritures", status_code=201)
def passer(corps: EcritureEntree, requete: Request, reponse: Response,
           cle: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)],
           ) -> dict[str, object]:
    try:
        r = _livre(requete).passer(cle, corps.libelle,
                                   [Ligne(l.compte, l.debit, l.credit) for l in corps.lignes])
    except CleDejaUtilisee as e:
        raise HTTPException(409, str(e)) from None
    except CompteInconnu as e:
        raise HTTPException(404, str(e)) from None
    except SoldeInsuffisant as e:
        raise HTTPException(422, {"code": "solde_insuffisant", "message": str(e)}) from None
    except EcritureRefusee as e:
        raise HTTPException(422, str(e)) from None
    if r.rejouee:
        reponse.status_code = 200        # même demande, même réponse, rien de nouveau
    return {"ecriture": r.ecriture_id, "rejouee": r.rejouee}


@routeur.get("/comptes/{code}/solde")
def solde(code: str, requete: Request) -> dict[str, object]:
    try:
        return {"compte": code, "solde": _livre(requete).solde(code)}
    except CompteInconnu as e:
        raise HTTPException(404, str(e)) from None


@routeur.get("/comptes/{code}/releve")
def releve(code: str, requete: Request, limite: int = 50,
           avant: int | None = None) -> dict[str, object]:
    mouvements = _livre(requete).releve(code, min(limite, 200), avant)
    suite = mouvements[-1]["ligne"] if len(mouvements) == limite else None
    return {"compte": code, "mouvements": mouvements, "avant": suite}
