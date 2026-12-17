"""Les variables du score de crédit, lues dans l'entrepôt en production (chapitre 16).

Même définition que mbokk.credit.variables, qui sert à l'entraînement sur des tables :
un test vérifie que les deux calculs donnent les mêmes valeurs. Deux codes pour une
même variable, c'est le risque classique d'un modèle qui se comporte en production
autrement qu'à l'entraînement ; le test est là pour l'empêcher."""
from collections.abc import Callable
from datetime import date, timedelta
from statistics import mean, pstdev

from psycopg_pool import ConnectionPool

from mbokk.donnees.entrepot import pseudonyme

FENETRE = 90


class SourceEntrepot:
    def __init__(self, reserve: ConnectionPool, cle_pseudo: bytes,
                 compte_du_client: Callable[[str], str],
                 retards_tontine: Callable[[str, date], list[int]] | None = None):
        self.reserve, self.cle = reserve, cle_pseudo
        self.compte_du_client = compte_du_client
        # Retards observés le jour J, cotisation par cotisation (domaine tontine).
        self.retards_tontine = retards_tontine or (lambda client, jour: [])

    def __call__(self, client: str, jour: date, montant: int) -> dict[str, float | None]:
        moi = pseudonyme(self.compte_du_client(client), self.cle)
        debut = jour - timedelta(days=FENETRE)
        with self.reserve.connection() as cx:
            premier = cx.execute("SELECT min(jour) FROM entrepot.operations "
                                 "WHERE compte_pseudo = %s", (moi,)).fetchone()
            lignes = cx.execute(
                "SELECT jour, type, montant, ecriture FROM entrepot.operations "
                "WHERE compte_pseudo = %s AND jour >= %s AND jour < %s",
                (moi, debut, jour)).fetchall()
            ecritures_envoi = [e for _, t, m, e in lignes if t == "envoi" and m < 0]
            contacts = cx.execute(
                "SELECT count(DISTINCT compte_pseudo) FROM entrepot.operations "
                "WHERE ecriture = ANY(%s) AND compte_pseudo <> %s "
                "AND nature_compte = 'portefeuille'", (ecritures_envoi, moi)).fetchone()
        inscription = premier[0] if premier and premier[0] else jour
        jours_actifs = min(FENETRE, max(1, (jour - max(debut, inscription)).days))
        rentrees = [(j, m) for j, t, m, _ in lignes if t in ("depot", "reception") and m > 0]
        total = sum(m for _, m in rentrees)
        par_jour = total / jours_actifs
        semaines = [0.0] * max(1, jours_actifs // 7)
        for j, m in rentrees:
            k = (j - debut).days // 7
            if k < len(semaines):
                semaines[k] += m
        irr = pstdev(semaines) / mean(semaines) if mean(semaines) > 0 else None
        retraits = -sum(m for _, t, m, _ in lignes if t == "retrait")
        retards = self.retards_tontine(client, jour)
        return {
            "anciennete": float((jour - inscription).days),
            "jours_rentree": float(len({j for j, _ in rentrees})),
            "rentrees_par_jour": par_jour,
            "irregularite": irr,
            "envois": float(len(ecritures_envoi)),
            "contacts": float(contacts[0] if contacts else 0),
            "part_retiree": retraits / total if total > 0 else None,
            "tontine_part_retard": (sum(r > 0 for r in retards) / len(retards)
                                    if retards else None),
            "tontine_retard_max": float(max(retards)) if retards else None,
            "ratio_pret_rentrees": montant / par_jour if par_jour > 0 else None,
        }
