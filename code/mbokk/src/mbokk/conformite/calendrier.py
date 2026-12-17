"""Le calendrier des obligations récurrentes (chapitre 21).

La liste vient du dossier de conformité de la cellule. Chaque ligne cite sa source ;
les fréquences et délais réglementaires se vérifient dans le texte en vigueur avant
d'être saisis, et la liste se versionne comme le code."""
from dataclasses import dataclass
from datetime import date, timedelta

import psycopg


@dataclass(frozen=True)
class Obligation:
    code: str
    intitule: str
    source: str
    frequence: str
    delai_jours: int
    responsable: str


# Liste de la cellule Sénégal. Les délais réglementaires sont À VÉRIFIER dans les textes.
OBLIGATIONS_SN = [
    Obligation("etats_bceao", "États périodiques d'activité de monnaie électronique",
               "Instruction BCEAO n° 008-05-2015 modifiée (délais à vérifier)", "mensuelle",
               15, "conformite"),
    Obligation("stats_reclamations", "Statistiques des réclamations",
               "Circulaire n° 005-2026/CB/CS (fréquence à vérifier)", "trimestrielle", 30,
               "conformite"),
    Obligation("rapport_lbcft", "Rapport annuel sur le dispositif LBC/FT",
               "Instruction BCEAO n° 001-03-2025 (délai à vérifier)", "annuelle", 90,
               "conformite"),
    Obligation("rapport_controle_interne", "Rapport annuel de contrôle interne",
               "Textes de la Commission bancaire (délai à vérifier)", "annuelle", 120,
               "conformite"),
    Obligation("formation_lbcft", "Formation LBC/FT de tout le personnel et des agents",
               "Politique de conformité (chapitre 6)", "annuelle", 0, "conformite"),
    Obligation("revue_operateurs", "Revue des opérateurs et de leurs rôles",
               "Politique de sécurité (chapitre 18)", "trimestrielle", 15, "conformite"),
    Obligation("revue_scenarios", "Révision des scénarios de détection",
               "Politique LBC/FT (chapitres 6 et 17)", "trimestrielle", 30, "conformite"),
    Obligation("equite_score", "Contrôle d'équité du score de crédit",
               "Convention avec l'institution partenaire (chapitre 16)", "mensuelle", 10,
               "data"),
    Obligation("restauration", "Exercice de restauration des sauvegardes",
               "Plan de reprise (chapitre 19)", "mensuelle", 7, "technique"),
    Obligation("couverture", "Couverture des fonds de la clientèle",
               "Instruction BCEAO n° 008-05-2015 modifiée (chapitre 18)", "quotidienne", 0,
               "finance"),
    Obligation("test_intrusion", "Test d'intrusion par un cabinet extérieur",
               "Politique de sécurité (chapitre 7)", "annuelle", 0, "technique"),
]


def debut_periode(jour: date, frequence: str) -> date:
    if frequence == "quotidienne":
        return jour
    if frequence == "mensuelle":
        return jour.replace(day=1)
    if frequence == "trimestrielle":
        return jour.replace(month=3 * ((jour.month - 1) // 3) + 1, day=1)
    return jour.replace(month=1, day=1)


def periode_suivante(debut: date, frequence: str) -> date:
    if frequence == "quotidienne":
        return debut + timedelta(days=1)
    mois = {"mensuelle": 1, "trimestrielle": 3, "annuelle": 12}[frequence]
    m = debut.month - 1 + mois
    return date(debut.year + m // 12, m % 12 + 1, 1)


def echeance(debut: date, o: Obligation) -> date:
    """La période se termine la veille du début de la suivante ; le délai court ensuite."""
    return periode_suivante(debut, o.frequence) - timedelta(days=1) + timedelta(days=o.delai_jours)


def synchroniser(cx: psycopg.Connection, obligations: list[Obligation]) -> None:
    """La liste du code fait foi : on ajoute, on met à jour, on désactive ce qui a disparu."""
    with cx.transaction():
        for o in obligations:
            cx.execute("INSERT INTO obligations(code, intitule, source, frequence, delai_jours, "
                       "responsable) VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (code) DO "
                       "UPDATE SET intitule = EXCLUDED.intitule, source = EXCLUDED.source, "
                       "frequence = EXCLUDED.frequence, delai_jours = EXCLUDED.delai_jours, "
                       "responsable = EXCLUDED.responsable, active = true",
                       (o.code, o.intitule, o.source, o.frequence, o.delai_jours,
                        o.responsable))
        cx.execute("UPDATE obligations SET active = false WHERE NOT (code = ANY(%s))",
                   ([o.code for o in obligations],))


def planifier(cx: psycopg.Connection, obligations: list[Obligation], du: date,
              au: date) -> int:
    """Crée les occurrences des périodes qui commencent entre du et au. Sans doublon."""
    n = 0
    for o in obligations:
        d = debut_periode(du, o.frequence)
        while d <= au:
            n += cx.execute("INSERT INTO occurrences(obligation, periode, echeance) "
                            "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                            (o.code, d, echeance(d, o))).rowcount
            d = periode_suivante(d, o.frequence)
    return n


def accomplir(cx: psycopg.Connection, obligation: str, periode: date, par: str,
              preuve: str) -> None:
    """Une obligation n'est faite que si l'on peut montrer la preuve."""
    if not preuve.strip():
        raise ValueError("une preuve est obligatoire")
    if cx.execute("UPDATE occurrences SET faite_le = now(), par = %s, preuve = %s "
                  "WHERE obligation = %s AND periode = %s AND faite_le IS NULL",
                  (par, preuve, obligation, periode)).rowcount != 1:
        raise ValueError(f"{obligation} {periode} : inconnue ou déjà faite")


def en_retard(cx: psycopg.Connection, jour: date) -> list[tuple[str, date, date, str]]:
    return [(o, p, e, r) for o, p, e, r in cx.execute(
        "SELECT c.obligation, c.periode, c.echeance, o.responsable FROM occurrences c "
        "JOIN obligations o ON o.code = c.obligation WHERE c.faite_le IS NULL "
        "AND c.echeance < %s AND o.active ORDER BY c.echeance", (jour,)).fetchall()]


def a_venir(cx: psycopg.Connection, jour: date, horizon: int = 14
            ) -> list[tuple[str, date, date, str]]:
    return [(o, p, e, r) for o, p, e, r in cx.execute(
        "SELECT c.obligation, c.periode, c.echeance, o.responsable FROM occurrences c "
        "JOIN obligations o ON o.code = c.obligation WHERE c.faite_le IS NULL "
        "AND c.echeance BETWEEN %s AND %s AND o.active ORDER BY c.echeance",
        (jour, jour + timedelta(days=horizon))).fetchall()]
