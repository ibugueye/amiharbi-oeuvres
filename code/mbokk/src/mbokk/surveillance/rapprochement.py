"""Le rapprochement automatique du compte de cantonnement (chapitres 5, 11 et 20).

La banque fournit chaque matin le relevé de la veille, au format ISO 20022 camt.053.
On l'importe, on l'apparie avec les lignes du grand livre, et on classe le reste :
décalage de date (se résorbe seul) ou écart (une cause à trouver). Un écart grave
suspend les sorties de fonds jusqu'à ce qu'une personne l'explique."""
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

import psycopg

from mbokk.suspensions import actives, suspendre


@dataclass(frozen=True)
class LigneReleve:
    jour: date
    reference: str
    montant: int            # positif : crédit sur le compte bancaire
    libelle: str


def lire_camt053(xml: bytes) -> list[LigneReleve]:
    """Lit les écritures (Ntry) d'un relevé camt.053, quel que soit l'espace de noms."""
    racine = ET.fromstring(xml)

    def local(e: ET.Element) -> str:
        return e.tag.rsplit("}", 1)[-1]

    def enfant(e: ET.Element, *chemin: str) -> ET.Element | None:
        for nom in chemin:
            suivant = next((x for x in e if local(x) == nom), None)
            if suivant is None:
                return None
            e = suivant
        return e

    lignes = []
    for ntry in (e for e in racine.iter() if local(e) == "Ntry"):
        amt, sens = enfant(ntry, "Amt"), enfant(ntry, "CdtDbtInd")
        jour = enfant(ntry, "BookgDt", "Dt")
        ref = enfant(ntry, "AcctSvcrRef")
        info = enfant(ntry, "NtryDtls", "TxDtls", "RmtInf", "Ustrd")
        if amt is None or sens is None or jour is None or ref is None:
            raise ValueError("écriture de relevé incomplète")
        montant = int(Decimal(amt.text or "0"))          # le franc CFA n'a pas de décimales
        lignes.append(LigneReleve(date.fromisoformat(jour.text or ""), ref.text or "",
                                  montant if sens.text == "CRDT" else -montant,
                                  (info.text or "") if info is not None else ""))
    return lignes


def importer(cx: psycopg.Connection, compte: str, lignes: list[LigneReleve]) -> int:
    """Importer deux fois le même relevé ne crée aucun doublon."""
    n = 0
    for lg in lignes:
        r = cx.execute("INSERT INTO releves_bancaires(compte, jour, reference, montant, libelle) "
                       "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                       (compte, lg.jour, lg.reference, lg.montant, lg.libelle))
        n += r.rowcount
    return n


@dataclass
class Resultat:
    apparies: int = 0
    decalages: list[str] = field(default_factory=list)       # se résorbent seuls
    ecarts: list[str] = field(default_factory=list)          # une cause à trouver
    suspension: int | None = None


def rapprocher(cx: psycopg.Connection, compte: str, jour: date,
               tolerance_jours: int = 1) -> Resultat:
    """Apparie, jusqu'au jour inclus, le grand livre et le relevé du compte bancaire.

    1. Par la référence : le libellé bancaire contient la clé d'idempotence de
       l'écriture (« MBOKK/depot:… »), que Mbokk inscrit dans chaque virement.
    2. À défaut, par le montant, à un jour près, si l'appariement est unique."""
    livre = [dict(id=e, cle=c, montant=m, jour=j) for e, c, m, j in cx.execute(
        "SELECT e.id, e.cle, l.debit - l.credit, (l.horodatage AT TIME ZONE 'Africa/Dakar')::date "
        "FROM lignes l JOIN ecritures e ON e.id = l.ecriture_id WHERE l.compte = %s "
        "AND (l.horodatage AT TIME ZONE 'Africa/Dakar')::date <= %s ORDER BY l.id",
        (compte, jour))]
    banque = [dict(ref=r, montant=m, jour=j, libelle=lb) for r, m, j, lb in cx.execute(
        "SELECT reference, montant, jour, libelle FROM releves_bancaires "
        "WHERE compte = %s AND jour <= %s ORDER BY id", (compte, jour))]
    res = Resultat()
    restant = []
    for b in banque:
        trouve = next((x for x in livre if f"MBOKK/{x['cle']}" in str(b["libelle"])
                       and x["montant"] == b["montant"]), None)
        if trouve:
            livre.remove(trouve)
            res.apparies += 1
        else:
            restant.append(b)
    for b in restant:
        proches = [x for x in livre if x["montant"] == b["montant"]
                   and abs((x["jour"] - b["jour"]).days) <= tolerance_jours]
        if len(proches) == 1:
            livre.remove(proches[0])
            res.apparies += 1
        else:
            res.ecarts.append(f"Mouvement bancaire inconnu du grand livre : {b['ref']} "
                              f"{b['montant']} le {b['jour']}")
    for x in livre:
        if jour - x["jour"] <= timedelta(days=tolerance_jours):
            res.decalages.append(f"Écriture {x['id']} ({x['cle']}) pas encore à la banque")
        else:
            res.ecarts.append(f"Écriture {x['id']} ({x['cle']}) absente du relevé "
                              f"depuis le {x['jour']}")
    deja = [i for i, m in actives(cx) if m.startswith(f"Rapprochement {compte}")]
    if res.ecarts and not deja:
        res.suspension = suspendre(cx, f"Rapprochement {compte} au {jour} : "
                                       f"{len(res.ecarts)} écart(s)", "rapprochement automatique")
    return res
