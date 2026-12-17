"""Qui parle à Mbokk ? Appareils enregistrés, requêtes signées, code secret (chapitre 14).

Trois preuves se combinent :
- l'appareil : une clé secrète, créée à l'enregistrement et gardée dans le coffre du
  téléphone, signe chaque requête ;
- le numéro : un code à usage unique, envoyé par SMS, autorise l'enregistrement ;
- la personne : le code secret confirme chaque opération qui débite de l'argent."""
import hashlib
import hmac
import os
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from psycopg_pool import ConnectionPool

from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles

FENETRE = timedelta(minutes=5)        # âge maximal d'une requête signée
DUREE_CODE_SMS = timedelta(minutes=5)
ESSAIS_CODE_SMS = 3
SMS_PAR_HEURE = 3
QUARANTAINE = timedelta(hours=72)     # nouvel appareil d'un client existant (chapitre 7)
ESSAIS_CODE_SECRET = 3
CODES_INTERDITS = {"0000", "1234", "1111", "123456", "000000", "4321", "2580"}


def empreinte_code(pin: str, sel: bytes) -> bytes:
    """scrypt, volontairement coûteux : ralentir une attaque hors ligne (chapitre 7)."""
    return hashlib.scrypt(pin.encode(), salt=sel, n=2**14, r=8, p=1, dklen=32)


def message_a_signer(methode: str, chemin: str, horodatage: int, nonce: str,
                     corps: bytes) -> bytes:
    return "\n".join([methode.upper(), chemin, str(horodatage), nonce,
                      hashlib.sha256(corps).hexdigest()]).encode()


def signer(cle: bytes, methode: str, chemin: str, horodatage: int, nonce: str,
           corps: bytes) -> str:
    return hmac.new(cle, message_a_signer(methode, chemin, horodatage, nonce, corps),
                    hashlib.sha256).hexdigest()


class Acces:
    def __init__(self, reserve: ConnectionPool, portefeuilles: Portefeuilles, poivre: bytes,
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.pf, self.poivre, self.horloge = reserve, portefeuilles, poivre, horloge

    def _hache_sms(self, telephone: str, code: str) -> str:
        return hmac.new(self.poivre, f"{telephone}:{code}".encode(), hashlib.sha256).hexdigest()

    # -- 1. Enregistrer un appareil --------------------------------------------------------
    def demander_code_sms(self, telephone: str) -> None:
        """Envoie un code à six chiffres au numéro, au plus trois fois par heure."""
        client = self.pf.par_telephone(telephone)
        code = f"{secrets.randbelow(10**6):06d}"
        maintenant = self.horloge()
        with self.reserve.connection() as cx, cx.transaction():
            ligne = cx.execute("SELECT envoyes, fenetre_le FROM codes_sms WHERE telephone = %s "
                               "FOR UPDATE", (client.telephone,)).fetchone()
            envoyes = 1
            if ligne and maintenant - ligne[1] < timedelta(hours=1):
                if ligne[0] >= SMS_PAR_HEURE:
                    raise OperationRefusee("trop_de_codes", "Trop de demandes : réessayez "
                                           "dans une heure")
                envoyes = ligne[0] + 1
            fenetre = ligne[1] if ligne and envoyes > 1 else maintenant
            cx.execute("INSERT INTO codes_sms(telephone, hache, expire_le, essais, envoyes, "
                       "fenetre_le) VALUES (%s, %s, %s, 0, %s, %s) ON CONFLICT (telephone) DO "
                       "UPDATE SET hache = EXCLUDED.hache, expire_le = EXCLUDED.expire_le, "
                       "essais = 0, envoyes = EXCLUDED.envoyes, fenetre_le = EXCLUDED.fenetre_le",
                       (client.telephone, self._hache_sms(client.telephone, code),
                        maintenant + DUREE_CODE_SMS, envoyes, fenetre))
            cx.execute("INSERT INTO sms_sortants(telephone, texte) VALUES (%s, %s)",
                       (client.telephone, f"Votre code Mbokk : {code}. Ne le donnez à personne, "
                        "même à un agent ou à un employé de Mbokk."))

    def enregistrer_appareil(self, telephone: str, code: str, nom: str) -> tuple[str, bytes]:
        """Vérifie le code SMS et renvoie l'identifiant et la clé du nouvel appareil."""
        client = self.pf.par_telephone(telephone)
        with self.reserve.connection() as cx, cx.transaction():
            ligne = cx.execute("SELECT hache, expire_le, essais FROM codes_sms "
                               "WHERE telephone = %s FOR UPDATE", (client.telephone,)).fetchone()
            if ligne is None or self.horloge() > ligne[1] or ligne[2] >= ESSAIS_CODE_SMS:
                raise OperationRefusee("code_sms_invalide", "Code expiré : demandez-en un autre")
            if not hmac.compare_digest(ligne[0], self._hache_sms(client.telephone, code)):
                cx.execute("UPDATE codes_sms SET essais = essais + 1 WHERE telephone = %s",
                           (client.telephone,))
                raise OperationRefusee("code_sms_invalide", "Code incorrect")
            cx.execute("DELETE FROM codes_sms WHERE telephone = %s", (client.telephone,))
            deja = cx.execute("SELECT count(*) FROM appareils WHERE client = %s AND actif",
                              (client.id,)).fetchone()[0]  # type: ignore[index]
            aid, cle = "AP-" + secrets.token_hex(6).upper(), os.urandom(32)
            # Premier appareil : aucune attente. Appareil supplémentaire : quarantaine.
            quarantaine = self.horloge() + QUARANTAINE if deja else None
            cx.execute("INSERT INTO appareils(id, client, cle, nom, quarantaine_jusqua) "
                       "VALUES (%s, %s, %s, %s, %s)", (aid, client.id, cle, nom, quarantaine))
            if deja:
                cx.execute("INSERT INTO sms_sortants(telephone, texte) VALUES (%s, %s)",
                           (client.telephone, f"Un nouvel appareil ({nom}) a été ajouté à votre "
                            "compte Mbokk. Si ce n'est pas vous, appelez le service client."))
        return aid, cle

    def retirer_appareil(self, client_id: str, aid: str) -> None:
        with self.reserve.connection() as cx:
            cx.execute("UPDATE appareils SET actif = false WHERE id = %s AND client = %s",
                       (aid, client_id))

    # -- 2. Authentifier chaque requête ---------------------------------------------------
    def authentifier(self, aid: str, methode: str, chemin: str, horodatage: int, nonce: str,
                     corps: bytes, signature: str) -> tuple[str, str]:
        """Renvoie (client, appareil) si la requête est authentique, fraîche et nouvelle."""
        refus = OperationRefusee("non_authentifie", "Requête non authentifiée")
        maintenant = self.horloge()
        if abs(maintenant.timestamp() - horodatage) > FENETRE.total_seconds():
            raise refus
        with self.reserve.connection() as cx, cx.transaction():
            ligne = cx.execute("SELECT client, cle FROM appareils WHERE id = %s AND actif",
                               (aid,)).fetchone()
            if ligne is None:
                raise refus
            attendue = signer(bytes(ligne[1]), methode, chemin, horodatage, nonce, corps)
            if not hmac.compare_digest(attendue, signature):
                raise refus
            # Anti-rejeu : le nonce est inscrit ; une seconde fois, l'insertion ne fait rien.
            nouveau = cx.execute("INSERT INTO nonces(appareil, nonce) VALUES (%s, %s) "
                                 "ON CONFLICT DO NOTHING", (aid, nonce)).rowcount
            if not nouveau:
                raise refus
            cx.execute("UPDATE appareils SET dernier_usage = %s WHERE id = %s",
                       (maintenant, aid))
        return str(ligne[0]), aid

    def purger_nonces(self) -> int:
        with self.reserve.connection() as cx:
            return cx.execute("DELETE FROM nonces WHERE vu_le < %s",
                              (self.horloge() - 2 * FENETRE,)).rowcount

    # -- 3. Le code secret ---------------------------------------------------------------
    def definir_code(self, client_id: str, pin: str) -> None:
        if not (pin.isdigit() and 4 <= len(pin) <= 6):
            raise OperationRefusee("code_invalide", "Le code secret compte 4 à 6 chiffres")
        if pin in CODES_INTERDITS or len(set(pin)) == 1:
            raise OperationRefusee("code_trop_simple", "Ce code est trop facile à deviner")
        sel = os.urandom(16)
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO codes_secrets(client, sel, hache) VALUES (%s, %s, %s) "
                       "ON CONFLICT (client) DO UPDATE SET sel = EXCLUDED.sel, "
                       "hache = EXCLUDED.hache, echecs = 0",
                       (client_id, sel, empreinte_code(pin, sel)))

    def verifier_code(self, client_id: str, pin: str) -> None:
        """Lève une erreur si le code est faux ou bloqué. Trois échecs bloquent le code."""
        with self.reserve.connection() as cx, cx.transaction():
            ligne = cx.execute("SELECT sel, hache, echecs FROM codes_secrets WHERE client = %s "
                               "FOR UPDATE", (client_id,)).fetchone()
            if ligne is None:
                raise OperationRefusee("code_non_defini", "Définissez d'abord votre code secret")
            if ligne[2] >= ESSAIS_CODE_SECRET:
                raise OperationRefusee("code_bloque", "Code bloqué : rendez-vous chez un agent "
                                       "avec votre pièce d'identité")
            if hmac.compare_digest(empreinte_code(pin, bytes(ligne[0])), bytes(ligne[1])):
                cx.execute("UPDATE codes_secrets SET echecs = 0 WHERE client = %s", (client_id,))
                return
            cx.execute("UPDATE codes_secrets SET echecs = echecs + 1 WHERE client = %s",
                       (client_id,))
        restants = ESSAIS_CODE_SECRET - ligne[2] - 1
        raise OperationRefusee("code_faux", f"Code incorrect. Essais restants : {restants}")

    def confirmer_operation(self, client_id: str, aid: str | None, pin: str) -> None:
        """Pour toute opération qui débite de l'argent : appareil hors quarantaine, bon code."""
        if aid is not None:
            with self.reserve.connection() as cx:
                q = cx.execute("SELECT quarantaine_jusqua FROM appareils WHERE id = %s",
                               (aid,)).fetchone()
            if q and q[0] and self.horloge() < q[0]:
                raise OperationRefusee("appareil_en_quarantaine",
                                       "Nouvel appareil : les envois seront possibles "
                                       "72 heures après son ajout")
        self.verifier_code(client_id, pin)

    def sms_envoyes(self, telephone: str) -> list[str]:
        """La passerelle simulée : ce qui serait parti par SMS (pour les tests et la démo)."""
        with self.reserve.connection() as cx:
            return [t for (t,) in cx.execute("SELECT texte FROM sms_sortants WHERE telephone = %s "
                                             "ORDER BY id", (telephone,))]
