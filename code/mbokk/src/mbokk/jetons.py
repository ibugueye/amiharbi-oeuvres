"""Jetons signés : un contenu JSON et sa signature HMAC, pour les devis et les notifications."""
import base64
import hashlib
import hmac
import json
from typing import Any


class JetonInvalide(Exception):
    pass


def _b64(donnees: bytes) -> str:
    return base64.urlsafe_b64encode(donnees).rstrip(b"=").decode()


def _de_b64(texte: str) -> bytes:
    return base64.urlsafe_b64decode(texte + "=" * (-len(texte) % 4))


def signature(corps: bytes, secret: bytes) -> str:
    return _b64(hmac.new(secret, corps, hashlib.sha256).digest())


def verifier(corps: bytes, sig: str, secret: bytes) -> bool:
    return hmac.compare_digest(signature(corps, secret), sig)


def signer(contenu: dict[str, Any], secret: bytes) -> str:
    corps = json.dumps(contenu, sort_keys=True).encode()
    return _b64(corps) + "." + signature(corps, secret)


def lire(jeton: str, secret: bytes) -> dict[str, Any]:
    try:
        corps_b64, sig = jeton.split(".")
        corps = _de_b64(corps_b64)
        if not verifier(corps, sig, secret):
            raise ValueError
        contenu: dict[str, Any] = json.loads(corps)
        return contenu
    except (ValueError, TypeError):
        raise JetonInvalide("Jeton invalide ou modifié") from None
