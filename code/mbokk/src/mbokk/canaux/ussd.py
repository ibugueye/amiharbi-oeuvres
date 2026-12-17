"""Les menus USSD de Mbokk (chapitre 14).

La passerelle de l'opérateur envoie, à chaque saisie, l'identifiant de la session, le
numéro de l'abonné et TOUT ce qu'il a saisi depuis le début, séparé par « * ».
Exemple : « 2*772222222*5000*2468 » = menu 2, numéro, montant, code secret.
On répond « CON … » pour continuer, « END … » pour terminer. 182 caractères au plus."""
import json
from typing import Any

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from mbokk.acces.api import Acces
from mbokk.portefeuilles.api import OperationRefusee, Portefeuilles
from mbokk.tontine.api import Tontines

LONGUEUR_MAX = 182

# Les textes wolof sont à faire relire par des locuteurs avant toute mise en service.
TEXTES: dict[str, dict[str, str]] = {
    "fr": {
        "accueil": "Mbokk\n1. Solde\n2. Envoyer\n3. Tontine\n4. Confirmer un retrait\n5. Langue",
        "code": "Code secret :",
        "solde": "Votre solde : {solde} F",
        "numero": "Numéro du destinataire :",
        "montant": "Montant :",
        "devis": "Envoyer {montant} F à {nom}\nFrais : {frais} F\nCode secret pour confirmer :",
        "envoye": "Envoi effectué. Merci.",
        "cercles": "Vos cercles :\n{liste}",
        "aucun_cercle": "Vous n'avez pas de cercle en cours.",
        "cotiser": "Cotiser {montant} F à {nom}\nCode secret :",
        "cotise": "Cotisation payée (tour {tour}).",
        "retrait": "Retrait de {montant} F chez {agent}\nCode secret pour confirmer :",
        "aucun_retrait": "Aucune demande de retrait. Demandez à l'agent de la saisir.",
        "retire": "Retrait confirmé. L'agent peut vous remettre l'argent.",
        "langues": "1. Français\n2. Wolof",
        "langue_ok": "Langue enregistrée.",
        "inconnu": "Pas de compte Mbokk à ce numéro. Rendez-vous chez un agent.",
        "choix": "Choix invalide.",
    },
    "wo": {
        "accueil": "Mbokk\n1. Xool sa xaalis\n2. Yónnee xaalis\n3. Natt\n4. Dëggal genne"
                   "\n5. Làkk",
        "code": "Dugal sa code :",
        "solde": "Sa xaalis : {solde} F",
        "numero": "Nimero bi ngay yónnee :",
        "montant": "Ñaata :",
        "devis": "Yónnee {montant} F {nom}\nFrais : {frais} F\nDugal sa code ngir dëggal :",
        "envoye": "Yónnee na. Jërëjëf.",
        "cercles": "Say natt :\n{liste}",
        "aucun_cercle": "Amoo natt bu dox.",
        "cotiser": "Fey {montant} F ci {nom}\nDugal sa code :",
        "cotise": "Fey nga (tour {tour}).",
        "retrait": "Genne {montant} F ci {agent}\nDugal sa code ngir dëggal :",
        "aucun_retrait": "Amul genne bu ñu bind. Wax ak agent bi.",
        "retire": "Dëggal nga. Agent bi mën na la jox xaalis bi.",
        "langues": "1. Français\n2. Wolof",
        "langue_ok": "Làkk bi des na.",
        "inconnu": "Amoo compte Mbokk ci nimero bii. Demal ci benn agent.",
        "choix": "Tànnéef bi baaxul.",
    },
}


def ecran(debut: str, texte: str) -> str:
    """Un écran USSD : « CON » ou « END », et jamais plus de 182 caractères."""
    reponse = f"{debut} {texte}"
    if len(reponse) > LONGUEUR_MAX:
        reponse = reponse[:LONGUEUR_MAX - 1] + "…"
    return reponse


def montant_franc(n: int) -> str:
    return f"{n:,}".replace(",", " ")


class MenuUssd:
    def __init__(self, reserve: ConnectionPool, pf: Portefeuilles, acces: Acces,
                 tontines: Tontines):
        self.reserve, self.pf, self.acces, self.tontines = reserve, pf, acces, tontines

    def repondre(self, session: str, telephone: str, texte: str) -> str:
        """Point d'entrée. Une saisie déjà traitée reçoit la même réponse, sans être refaite."""
        donnees = self._session(session, telephone)
        if texte in donnees.get("reponses", {}):
            return str(donnees["reponses"][texte])
        reponse = self._calculer(donnees, telephone, texte)
        donnees.setdefault("reponses", {})[texte] = reponse
        self._enregistrer(session, donnees)
        return reponse

    def _session(self, session: str, telephone: str) -> dict[str, Any]:
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO sessions_ussd(id, telephone) VALUES (%s, %s) "
                       "ON CONFLICT DO NOTHING", (session, telephone))
            ligne = cx.execute("SELECT telephone, donnees FROM sessions_ussd WHERE id = %s",
                               (session,)).fetchone()
        if ligne is None or ligne[0] != telephone:
            raise OperationRefusee("session_invalide", "Session invalide")
        return dict(ligne[1])

    def _enregistrer(self, session: str, donnees: dict[str, Any]) -> None:
        with self.reserve.connection() as cx:
            cx.execute("UPDATE sessions_ussd SET donnees = %s, maj_le = now() WHERE id = %s",
                       (Jsonb(json.loads(json.dumps(donnees))), session))

    def _calculer(self, donnees: dict[str, Any], telephone: str, texte: str) -> str:
        try:
            client = self.pf.par_telephone(telephone)
        except OperationRefusee:
            return ecran("END", TEXTES["fr"]["inconnu"])
        t = TEXTES[self.pf.langue(client.id)]
        saisies = texte.split("*") if texte else []
        try:
            return self._menu(donnees, client.id, t, saisies)
        except OperationRefusee as e:
            return ecran("END", e.message)

    def _menu(self, donnees: dict[str, Any], cid: str, t: dict[str, str],
              s: list[str]) -> str:
        if not s:
            return ecran("CON", t["accueil"])
        choix, n = s[0], len(s)
        if choix == "1":                                   # solde
            if n == 1:
                return ecran("CON", t["code"])
            self.acces.verifier_code(cid, s[1])
            return ecran("END", t["solde"].format(solde=montant_franc(self.pf.solde(cid))))
        if choix == "2":                                   # envoi
            if n == 1:
                return ecran("CON", t["numero"])
            if n == 2:
                return ecran("CON", t["montant"])
            if n == 3:
                if not s[2].isdigit():
                    return ecran("END", t["choix"])
                devis, jeton = self.pf.devis_envoi(cid, s[1], int(s[2]))
                donnees["jeton"] = jeton                   # le même devis pour la confirmation
                return ecran("CON", t["devis"].format(montant=montant_franc(devis.montant),
                                                      nom=devis.nom_masque,
                                                      frais=montant_franc(devis.frais)))
            self.acces.verifier_code(cid, s[3])
            self.pf.envoyer(cid, donnees["jeton"])
            return ecran("END", t["envoye"])
        if choix == "3":                                   # tontine
            cercles = self.tontines.cercles_de(cid)[:5]
            if not cercles:
                return ecran("END", t["aucun_cercle"])
            if n == 1:
                liste = "\n".join(f"{i}. {c['nom'][:20]}" for i, c in enumerate(cercles, 1))
                return ecran("CON", t["cercles"].format(liste=liste))
            if not s[1].isdigit() or not 1 <= int(s[1]) <= len(cercles):
                return ecran("END", t["choix"])
            cercle = cercles[int(s[1]) - 1]
            if n == 2:
                return ecran("CON", t["cotiser"].format(
                    montant=montant_franc(cercle["cotisation"]), nom=cercle["nom"][:20]))
            self.acces.verifier_code(cid, s[2])
            r = self.tontines.cotiser(cercle["id"], cid)
            return ecran("END", t["cotise"].format(tour=r["tour"]))
        if choix == "4":                                   # confirmer un retrait
            demande = self.pf.retrait_en_attente(cid)
            if demande is None:
                return ecran("END", t["aucun_retrait"])
            if n == 1:
                donnees["retrait"] = demande[0]
                return ecran("CON", t["retrait"].format(montant=montant_franc(demande[1]),
                                                        agent=demande[2][:20]))
            self.acces.verifier_code(cid, s[1])
            self.pf.confirmer_retrait(cid, donnees.get("retrait", demande[0]))
            return ecran("END", t["retire"])
        if choix == "5":                                   # langue
            if n == 1:
                return ecran("CON", t["langues"])
            langue = {"1": "fr", "2": "wo"}.get(s[1])
            if langue is None:
                return ecran("END", t["choix"])
            self.pf.choisir_langue(cid, langue)
            return ecran("END", TEXTES[langue]["langue_ok"])
        return ecran("END", t["choix"])
