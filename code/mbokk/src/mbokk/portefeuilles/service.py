"""Service des portefeuilles : ouvrir, déposer, retirer, envoyer (chapitre 10)."""
import re
import secrets
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from mbokk import jetons
from mbokk.evenements import emettre
from mbokk.grand_livre.api import (
    GrandLivre,
    Ligne,
    Limite,
    PlafondDepasse,
    SoldeInsuffisant,
)
from mbokk.portefeuilles import regles

DUREE_DEVIS = timedelta(minutes=5)
DUREE_RETRAIT = timedelta(minutes=10)


class OperationRefusee(Exception):
    """Refus explicable au client : un code stable pour les applications, un message lisible."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass(frozen=True)
class Client:
    id: str
    telephone: str
    nom: str
    niveau: int
    ppe: bool
    agent: bool
    statut: str
    compte: str


@dataclass(frozen=True)
class Devis:
    id: str
    client: str
    destinataire: str
    nom_masque: str          # ce que l'expéditeur voit du destinataire avant de confirmer
    montant: int
    frais: int
    total: int
    expire_le: int           # secondes depuis 1970, UTC


@dataclass(frozen=True)
class DemandeRetrait:
    id: str
    agent: str
    client: str
    montant: int
    expire_le: datetime


# -- Petites fonctions sans base --------------------------------------------------

def normaliser_telephone(numero: str, indicatif: str = "221") -> str:
    """Ramène un numéro saisi au format international (+221771234567)."""
    chiffres = re.sub(r"[\s.\-()]", "", numero)
    if chiffres.startswith("00"):
        chiffres = "+" + chiffres[2:]
    if not chiffres.startswith("+"):
        chiffres = f"+{indicatif}{chiffres}"
    if not re.fullmatch(r"\+[1-9]\d{7,14}", chiffres):
        raise OperationRefusee("telephone_invalide", f"Numéro invalide : {numero}")
    return chiffres


def masquer_nom(nom: str) -> str:
    """« Modou Diop » devient « Modou D. » : assez pour reconnaître, pas assez pour espionner."""
    mots = nom.split()
    if len(mots) == 1:
        return mots[0]
    return " ".join(mots[:-1]) + f" {mots[-1][0]}."


def nouvel_identifiant(prefixe: str) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # sans 0/O ni 1/I, faciles à confondre
    return prefixe + "-" + "".join(secrets.choice(alphabet) for _ in range(8))


def signer_devis(devis: Devis, secret: bytes) -> str:
    return jetons.signer(asdict(devis), secret)


def lire_devis(jeton: str, secret: bytes) -> Devis:
    try:
        return Devis(**jetons.lire(jeton, secret))
    except (jetons.JetonInvalide, TypeError):
        raise OperationRefusee("devis_invalide", "Devis invalide ou modifié") from None


# -- Le service ---------------------------------------------------------------------

class Portefeuilles:
    def __init__(self, reserve: ConnectionPool, livre: GrandLivre, secret: bytes,
                 indicatif: str = "221", devise: str = "XOF",
                 horloge: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.reserve, self.livre, self.secret = reserve, livre, secret
        self.indicatif, self.devise, self.horloge = indicatif, devise, horloge

    # -- Clients ----------------------------------------------------------------------
    def ouvrir(self, telephone: str, nom: str, agent: bool = False) -> Client:
        """Ouvre un client et son portefeuille. Rejouer l'appel renvoie le même client."""
        telephone = normaliser_telephone(telephone, self.indicatif)
        if not nom.strip():
            raise OperationRefusee("nom_invalide", "Le nom est obligatoire")
        existant = self._par_telephone(telephone)
        if existant:
            return existant
        cid = nouvel_identifiant("A" if agent else "C")
        compte = f"W-{cid}"
        # D'abord le compte (idempotent, sans effet s'il reste orphelin), puis le client.
        self.livre.ouvrir_compte(compte, f"Portefeuille de {nom}", self.devise, "passif",
                                 client=True)
        with self.reserve.connection() as cx, cx.transaction():
            cx.execute("INSERT INTO clients(id, telephone, nom, agent, compte) "
                       "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (telephone) DO NOTHING",
                       (cid, telephone, nom.strip(), agent, compte))
        client = self._par_telephone(telephone)
        assert client is not None
        return client

    def client(self, cid: str) -> Client:
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT id, telephone, nom, niveau, ppe, agent, statut, compte "
                               "FROM clients WHERE id = %s", (cid,)).fetchone()
        if ligne is None:
            raise OperationRefusee("client_inconnu", "Client inconnu")
        return Client(*ligne)

    def par_compte(self, compte: str) -> Client | None:
        """Le client titulaire d'un portefeuille, ou None pour un compte interne."""
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT id, telephone, nom, niveau, ppe, agent, statut, compte "
                               "FROM clients WHERE compte = %s", (compte,)).fetchone()
        return Client(*ligne) if ligne else None

    def _par_telephone(self, telephone: str) -> Client | None:
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT id, telephone, nom, niveau, ppe, agent, statut, compte "
                               "FROM clients WHERE telephone = %s", (telephone,)).fetchone()
        return Client(*ligne) if ligne else None

    def par_telephone(self, telephone: str) -> Client:
        client = self._par_telephone(normaliser_telephone(telephone, self.indicatif))
        if client is None:
            raise OperationRefusee("destinataire_inconnu", "Aucun client Mbokk à ce numéro")
        return client

    def changer(self, cid: str, auteur: str, niveau: int | None = None,
                statut: str | None = None, motif: str = "") -> Client:
        """Change le niveau ou le statut d'un client, et le journalise dans la même transaction."""
        with self.reserve.connection() as cx, cx.transaction():
            if niveau is not None:
                cx.execute("UPDATE clients SET niveau = %s WHERE id = %s", (niveau, cid))
            if statut is not None:
                cx.execute("UPDATE clients SET statut = %s WHERE id = %s", (statut, cid))
            cx.execute("INSERT INTO journal_clients(client, evenement, detail, auteur) "
                       "VALUES (%s, %s, %s, %s)",
                       (cid, "changement", Jsonb({"niveau": niveau, "statut": statut,
                                                  "motif": motif}), auteur))
            emettre(cx, "client.modifie", "client",
                    {"client": cid, "niveau": niveau, "statut": statut})
        return self.client(cid)

    def langue(self, cid: str) -> str:
        with self.reserve.connection() as cx:
            return str(cx.execute("SELECT langue FROM clients WHERE id = %s",
                                  (cid,)).fetchone()[0])  # type: ignore[index]

    def choisir_langue(self, cid: str, langue: str) -> None:
        with self.reserve.connection() as cx:
            cx.execute("UPDATE clients SET langue = %s WHERE id = %s", (langue, cid))

    def retrait_en_attente(self, cid: str) -> tuple[str, int, str] | None:
        """La plus récente demande de retrait non expirée : (identifiant, montant, agent)."""
        with self.reserve.connection() as cx:
            ligne = cx.execute(
                "SELECT d.id, d.montant, a.nom FROM demandes_retrait d "
                "JOIN clients a ON a.id = d.agent WHERE d.client = %s "
                "AND d.statut = 'en_attente' AND d.expire_le > %s "
                "ORDER BY d.cree_le DESC LIMIT 1", (cid, self.horloge())).fetchone()
        return (str(ligne[0]), int(ligne[1]), str(ligne[2])) if ligne else None

    def journee_agent(self, agent_id: str) -> dict[str, int]:
        """Ce que l'agent voit en fin de journée : son float, ses dépôts, ses retraits."""
        agent = self.client(agent_id)
        if not agent.agent:
            raise OperationRefusee("pas_agent", "Réservé aux agents")
        debut = self.horloge().replace(hour=0, minute=0, second=0, microsecond=0)
        depots = retraits = nb = 0
        for m in self.livre.releve(agent.compte, limite=1000):
            if datetime.fromisoformat(str(m["horodatage"])) < debut:
                break
            montant, libelle = int(str(m["mouvement"])), str(m["libelle"])
            if libelle.startswith("Dépôt chez"):
                depots += -montant           # le float baisse : l'agent a reçu des espèces
            elif libelle.startswith("Retrait chez"):
                retraits += montant          # le float monte : l'agent a remis des espèces
            else:
                continue                     # achat ou revente de float : pas une opération client
            nb += 1
        return {"float": self.livre.solde(agent.compte), "operations": nb,
                "especes_recues": depots, "especes_remises": retraits}

    def solde(self, cid: str) -> int:
        return self.livre.solde(self.client(cid).compte)

    # -- Contrôles communs ----------------------------------------------------------------
    def verifier_actif(self, client: Client) -> None:
        if client.statut != "actif":
            # Message neutre : on ne dit pas pourquoi un compte est suspendu (chapitre 6).
            raise OperationRefusee("client_inactif", "Ce compte ne peut pas faire d'opération")

    def limite_sortie(self, client: Client, montant: int) -> Limite:
        """Refuse un montant hors plafond, et donne la limite sur 30 jours au grand livre."""
        p = regles.PLAFONDS[client.niveau]
        if montant > p.par_operation:
            raise OperationRefusee("plafond_operation",
                                   f"Montant supérieur à votre plafond de {p.par_operation} F")
        return Limite(client.compte, debits_max=p.par_30_jours,
                      depuis=self.horloge() - timedelta(days=30))

    def limites_avoirs(self, client: Client) -> tuple[Limite, ...]:
        # Les agents ont un plafond propre, fixé par leur contrat ; pas celui des clients.
        return () if client.agent else (Limite(client.compte, solde_max=regles.PLAFOND_AVOIRS),)

    def _passer(self, cle: str, libelle: str, lignes: list[Ligne],
                limites: tuple[Limite, ...]) -> int:
        """Passe l'écriture et traduit les refus du grand livre en refus explicables."""
        try:
            return self.livre.passer(cle, libelle, lignes, limites=limites).ecriture_id
        except SoldeInsuffisant:
            raise OperationRefusee("solde_insuffisant", "Solde insuffisant") from None
        except PlafondDepasse as e:
            if e.genre == "solde_max":
                raise OperationRefusee(
                    "plafond_avoirs", "Le portefeuille du bénéficiaire ne peut pas recevoir "
                    "ce montant (plafond réglementaire des avoirs)") from None
            raise OperationRefusee("plafond_30_jours",
                                   "Plafond de sorties sur 30 jours atteint") from None

    @staticmethod
    def _montant(montant: int) -> None:
        if not isinstance(montant, int) or montant <= 0:
            raise OperationRefusee("montant_invalide", "Le montant doit être un entier positif")

    # -- Dépôt chez un agent ----------------------------------------------------------------
    def deposer(self, agent_id: str, telephone: str, montant: int, cle: str) -> int:
        self._montant(montant)
        agent, client = self.client(agent_id), self.par_telephone(telephone)
        if not agent.agent:
            raise OperationRefusee("pas_agent", "Seul un agent peut enregistrer un dépôt")
        self.verifier_actif(agent)
        self.verifier_actif(client)
        return self._passer(f"depot:{cle}", f"Dépôt chez {agent.nom}", [
            Ligne(agent.compte, debit=montant), Ligne(client.compte, credit=montant)],
            self.limites_avoirs(client))

    # -- Retrait chez un agent, en deux temps ----------------------------------------------
    def demander_retrait(self, agent_id: str, telephone: str, montant: int) -> DemandeRetrait:
        """L'agent saisit la demande ; la cliente la confirme sur son propre téléphone."""
        self._montant(montant)
        agent, client = self.client(agent_id), self.par_telephone(telephone)
        if not agent.agent:
            raise OperationRefusee("pas_agent", "Seul un agent peut demander un retrait")
        self.verifier_actif(agent)
        self.verifier_actif(client)
        demande = DemandeRetrait(nouvel_identifiant("R"), agent.id, client.id, montant,
                                 self.horloge() + DUREE_RETRAIT)
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO demandes_retrait(id, agent, client, montant, expire_le) "
                       "VALUES (%s, %s, %s, %s, %s)",
                       (demande.id, demande.agent, demande.client, montant, demande.expire_le))
        return demande

    def confirmer_retrait(self, client_id: str, demande_id: str) -> int:
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT agent, client, montant, statut, expire_le, ecriture "
                               "FROM demandes_retrait WHERE id = %s", (demande_id,)).fetchone()
        if ligne is None or ligne[1] != client_id:
            # Même réponse si la demande n'existe pas ou n'est pas à ce client.
            raise OperationRefusee("retrait_introuvable", "Demande de retrait introuvable")
        agent_id, _, montant, statut, expire_le, ecriture = ligne
        if statut == "confirmee":
            return int(ecriture)                       # deuxième confirmation : même résultat
        if statut == "expiree" or self.horloge() > expire_le:
            self._marquer(demande_id, "expiree", None)
            raise OperationRefusee("retrait_expire", "Demande expirée : demandez à l'agent "
                                   "de recommencer")
        client, agent = self.client(client_id), self.client(agent_id)
        self.verifier_actif(client)
        eid = self._passer(f"retrait:{demande_id}", f"Retrait chez {agent.nom}", [
            Ligne(client.compte, debit=montant), Ligne(agent.compte, credit=montant)],
            (self.limite_sortie(client, montant),))
        # Si le programme s'arrête ici, la demande reste « en attente » ; une nouvelle
        # confirmation rejoue la même écriture (même clé) et termine le travail.
        self._marquer(demande_id, "confirmee", eid)
        return eid

    def _marquer(self, demande_id: str, statut: str, ecriture: int | None) -> None:
        with self.reserve.connection() as cx:
            cx.execute("UPDATE demandes_retrait SET statut = %s, ecriture = %s "
                       "WHERE id = %s AND statut = 'en_attente'", (statut, ecriture, demande_id))

    # -- Envoi entre clients, en deux temps -------------------------------------------------
    def devis_envoi(self, client_id: str, telephone_dest: str, montant: int) -> tuple[Devis, str]:
        """Calcule les frais et montre le bénéficiaire, sans rien débiter."""
        self._montant(montant)
        self._verifier_numero(telephone_dest)
        client, dest = self.client(client_id), self.par_telephone(telephone_dest)
        self.verifier_actif(client)
        if dest.id == client.id:
            raise OperationRefusee("envoi_a_soi_meme", "Vous ne pouvez pas vous envoyer "
                                   "de l'argent")
        self.limite_sortie(client, montant)          # refuser tôt un montant hors plafond
        g = regles.grille(self.horloge().date())
        frais = regles.appliquer_taux(montant, g.envoi_interne)
        devis = Devis(nouvel_identifiant("D"), client.id, dest.id, masquer_nom(dest.nom),
                      montant, frais, montant + frais,
                      int((self.horloge() + DUREE_DEVIS).timestamp()))
        return devis, signer_devis(devis, self.secret)

    def _verifier_numero(self, telephone: str) -> None:
        """Un numéro impossible dans son pays reçoit une explication, pas « inconnu »."""
        from mbokk.cellules import numero_invalide, pays_du_telephone  # module partagé

        tel = normaliser_telephone(telephone, self.indicatif)
        try:
            pays_du_telephone(tel)
        except ValueError:
            return                       # hors de l'union : la recherche dira « inconnu »
        message = numero_invalide(tel)
        if message:
            raise OperationRefusee("numero_invalide", message)

    def envoyer(self, client_id: str, jeton: str) -> int:
        """Exécute un devis signé. Le même devis ne s'exécute qu'une fois."""
        devis = lire_devis(jeton, self.secret)
        if devis.client != client_id:
            raise OperationRefusee("devis_invalide", "Ce devis n'est pas le vôtre")
        if self.horloge().timestamp() > devis.expire_le:
            raise OperationRefusee("devis_expire", "Devis expiré : recommencez l'envoi")
        client, dest = self.client(devis.client), self.client(devis.destinataire)
        self.verifier_actif(client)
        self.verifier_actif(dest)
        lignes = [Ligne(client.compte, debit=devis.total), Ligne(dest.compte, credit=devis.montant)]
        if devis.frais:
            lignes.append(Ligne(f"FRAIS-{self.devise}", credit=devis.frais))
        return self._passer(f"envoi:{devis.id}", f"Envoi à {devis.nom_masque}", lignes,
                            (self.limite_sortie(client, devis.total),
                             *self.limites_avoirs(dest)))
