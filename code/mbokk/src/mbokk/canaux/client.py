"""Client de référence : ce que fait l'application mobile, écrit en Python.

L'application Flutter suit exactement ce protocole. Ce client sert à le tester,
et de modèle pour tout autre canal (application de l'agent, partenaire)."""
import base64
import json
import secrets
import time
from collections.abc import Callable
from typing import Any

from mbokk.acces.api import signer


class ClientMbokk:
    """Enveloppe un client HTTP (httpx ou TestClient) et signe chaque requête."""

    def __init__(self, http: Any, horloge: Callable[[], float] = time.time):
        self.http, self.horloge = http, horloge
        self.appareil: str | None = None
        self.cle: bytes | None = None

    def enregistrer(self, telephone: str, lire_code_sms: Callable[[], str], nom: str) -> None:
        """Premier lancement : demander un code, le saisir, ranger la clé dans le coffre."""
        self.http.post("/v1/acces/code-sms", json={"telephone": telephone})
        r = self.http.post("/v1/acces/appareils", json={
            "telephone": telephone, "code": lire_code_sms(), "nom": nom})
        r.raise_for_status()
        self.appareil = r.json()["appareil"]
        self.cle = base64.b64decode(r.json()["cle"])   # dans le coffre du téléphone (Keystore)

    def appeler(self, methode: str, chemin: str, corps: dict[str, Any] | None = None,
                code_secret: str | None = None, nonce: str | None = None) -> Any:
        assert self.appareil and self.cle, "appareil non enregistré"
        donnees = json.dumps(corps).encode() if corps is not None else b""
        horodatage = int(self.horloge())
        nonce = nonce or secrets.token_hex(12)
        entetes = {"X-Appareil": self.appareil, "X-Horodatage": str(horodatage),
                   "X-Nonce": nonce, "Content-Type": "application/json",
                   "X-Signature": signer(self.cle, methode, chemin, horodatage, nonce, donnees)}
        if code_secret:
            entetes["X-Code-Secret"] = code_secret     # toujours sous TLS, jamais journalisé
        return self.http.request(methode, chemin, content=donnees, headers=entetes)
