"""Les contrôles du matin (chapitres 5, 9 et 20).

Chaque contrôle renvoie des anomalies classées par gravité. Une anomalie critique
réveille l'astreinte ; les autres ouvrent un ticket pour la journée."""
from dataclasses import dataclass
from datetime import datetime, timedelta

import psycopg

CRITIQUE, ELEVEE, NORMALE = "critique", "elevee", "normale"


@dataclass(frozen=True)
class Anomalie:
    gravite: str
    code: str
    message: str


def controles_du_matin(cx: psycopg.Connection, maintenant: datetime,
                       delai_transit: timedelta = timedelta(hours=24)) -> list[Anomalie]:
    a: list[Anomalie] = []
    for devise, d, c in cx.execute("SELECT co.devise, sum(l.debit), sum(l.credit) FROM lignes l "
                                   "JOIN comptes co ON co.code = l.compte GROUP BY co.devise"):
        if d != c:
            a.append(Anomalie(CRITIQUE, "balance",
                              f"Balance {devise} : {d} au débit, {c} au crédit"))
    # Portefeuilles et séquestres négatifs : impossibles si les déclencheurs font leur travail.
    for (code,) in cx.execute(
            "SELECT co.code FROM comptes co JOIN lignes l ON l.compte = co.code "
            "WHERE co.client GROUP BY co.code HAVING sum(l.credit) - sum(l.debit) < 0"):
        a.append(Anomalie(CRITIQUE, "client_negatif", f"Compte client négatif : {code}"))
    # Un cercle terminé doit avoir un séquestre vide.
    for cercle, code, solde in cx.execute(
            "SELECT c.id, c.compte, sum(l.credit) - sum(l.debit) FROM cercles c "
            "JOIN lignes l ON l.compte = c.compte WHERE c.statut = 'termine' "
            "GROUP BY c.id, c.compte HAVING sum(l.credit) - sum(l.debit) <> 0"):
        a.append(Anomalie(ELEVEE, "sequestre_residuel",
                          f"Cercle {cercle} terminé, séquestre {code} à {solde}"))
    # Rien ne reste en transit trop longtemps.
    for code, plus_ancien in cx.execute(
            "SELECT l.compte, min(l.horodatage) FROM lignes l WHERE l.compte LIKE 'TRANSIT-%%' "
            "GROUP BY l.compte HAVING sum(l.credit) - sum(l.debit) <> 0"):
        if maintenant - plus_ancien > delai_transit:
            a.append(Anomalie(ELEVEE, "transit_ancien",
                              f"Fonds en transit depuis plus de {delai_transit} : {code}"))
    for (n,) in cx.execute("SELECT count(*) FROM paiements WHERE a_examiner "
                           "AND etat NOT IN ('confirme', 'annule')"):
        if n:
            a.append(Anomalie(ELEVEE, "paiements_inconnus",
                              f"{n} paiement(s) sortant(s) au statut inconnu à examiner"))
    for compte, jour in cx.execute(
            "SELECT s.compte, s.jour FROM soldes_arretes s LEFT JOIN lignes l "
            "ON l.compte = s.compte AND l.horodatage < (s.jour + 1)::timestamp "
            "AT TIME ZONE 'Africa/Dakar' GROUP BY s.compte, s.jour, s.debits, s.credits "
            "HAVING s.debits <> coalesce(sum(l.debit), 0) "
            "OR s.credits <> coalesce(sum(l.credit), 0)"):
        a.append(Anomalie(CRITIQUE, "arrete_faux", f"Solde arrêté faux : {compte} au {jour}"))
    for (n,) in cx.execute("SELECT count(*) FROM alertes WHERE echeance < %s "
                           "AND etat IN ('ouverte', 'en_analyse', 'a_valider')", (maintenant,)):
        if n:
            a.append(Anomalie(NORMALE, "alertes_en_retard",
                              f"{n} alerte(s) de conformité au-delà de leur échéance"))
    return a
