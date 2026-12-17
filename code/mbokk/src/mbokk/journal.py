"""Journaux structurés : une ligne JSON par événement, lisible par une machine."""
import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

CHAMPS_INTERDITS = {"pin", "code_secret", "mot_de_passe", "numero_piece"}

# Identifiant de la requête en cours (chapitre 20) : posé par l'intergiciel, ajouté à
# chaque ligne écrite pendant la requête, quel que soit le module qui l'écrit.
requete_id: ContextVar[str | None] = ContextVar("requete_id", default=None)


class FormatJSON(logging.Formatter):
    def format(self, enr: logging.LogRecord) -> str:
        donnees = {
            "moment": datetime.fromtimestamp(enr.created, UTC).isoformat(),
            "niveau": enr.levelname,
            "module": enr.name,
            "message": enr.getMessage(),
        }
        rid = requete_id.get()
        if rid is not None:
            donnees["requete"] = rid
        for cle, valeur in getattr(enr, "contexte", {}).items():
            donnees[cle] = "***" if cle in CHAMPS_INTERDITS else valeur
        return json.dumps(donnees, ensure_ascii=False)


def configurer(niveau: str = "INFO") -> None:
    sortie = logging.StreamHandler(sys.stdout)
    sortie.setFormatter(FormatJSON())
    logging.basicConfig(level=niveau, handlers=[sortie], force=True)
