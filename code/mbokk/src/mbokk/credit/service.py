"""Demandes de microcrédit : noter, décider, garder la trace (chapitre 16).

Mbokk ne prête pas elle-même : l'institution de microfinance partenaire accorde et
porte le crédit (chapitre 2). Mbokk note la demande, applique la politique convenue
avec elle, et lui transmet les demandes acceptées. Ce module fait la première partie."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from mbokk.credit.grille import Grille
from mbokk.evenements import emettre
from mbokk.portefeuilles.api import OperationRefusee

# Variables d'une cliente à une date : calculées par le domaine des données.
SourceVariables = Callable[[str, date, int], dict[str, float | None]]


@dataclass(frozen=True)
class Politique:
    """Convenue avec l'institution partenaire, validée par son comité de crédit."""
    seuil_acceptation: int = 590
    seuil_revue: int = 570                       # entre les deux : un analyste regarde
    paliers: tuple[tuple[int, int], ...] = ((620, 100_000), (590, 50_000))
    premier_pret_max: int = 25_000               # on commence petit, on monte ensuite


@dataclass(frozen=True)
class Decision:
    demande: int
    decision: str
    score: int
    plafond: int
    raisons: list[str]


class Credit:
    def __init__(self, reserve: ConnectionPool, variables_de: SourceVariables,
                 politique: Politique | None = None):
        self.reserve, self.variables_de = reserve, variables_de
        self.politique = politique or Politique()

    # -- Grilles ----------------------------------------------------------------------------
    def installer_grille(self, definition: dict[str, Any], validee_par: str) -> None:
        Grille(definition)                       # refuse une grille mal formée
        with self.reserve.connection() as cx:
            cx.execute("INSERT INTO grilles_score(version, definition, validee_par) "
                       "VALUES (%s, %s, %s)",
                       (definition["version"], Jsonb(definition), validee_par))

    def activer(self, version: str) -> None:
        with self.reserve.connection() as cx, cx.transaction():
            cx.execute("UPDATE grilles_score SET active = false WHERE active")
            if cx.execute("UPDATE grilles_score SET active = true WHERE version = %s",
                          (version,)).rowcount != 1:
                raise ValueError(f"grille inconnue : {version}")

    def _grille_active(self) -> Grille:
        with self.reserve.connection() as cx:
            ligne = cx.execute("SELECT definition FROM grilles_score WHERE active").fetchone()
        if ligne is None:
            # Dégradation gracieuse (chapitre 4) : sans grille, pas de crédit, jamais au hasard.
            raise OperationRefusee("credit_indisponible",
                                   "Le crédit est momentanément indisponible.")
        return Grille(ligne[0])

    # -- Demandes ----------------------------------------------------------------------------
    def _plafond(self, score: int, deja_emprunte: bool) -> int:
        for seuil, montant in self.politique.paliers:
            if score >= seuil:
                return montant if deja_emprunte else min(montant,
                                                         self.politique.premier_pret_max)
        return 0

    def demander(self, client: str, montant: int, jour: date) -> Decision:
        grille = self._grille_active()
        valeurs = {k: (None if v is None or v != v else float(v))      # NaN -> None
                   for k, v in self.variables_de(client, jour, montant).items()}
        r = grille.noter(valeurs)
        p = self.politique
        with self.reserve.connection() as cx, cx.transaction():
            deja = cx.execute("SELECT EXISTS (SELECT 1 FROM demandes_credit WHERE client = %s "
                              "AND decision = 'acceptee')", (client,)).fetchone()
            plafond = self._plafond(r.score, bool(deja and deja[0]))
            if r.score >= p.seuil_acceptation and montant <= plafond:
                decision = "acceptee"
            elif r.score >= p.seuil_revue:
                decision = "revue"               # y compris un bon score qui demande trop
            else:
                decision, plafond = "refusee", 0
            ligne = cx.execute(
                "INSERT INTO demandes_credit(client, montant, version, variables, score, "
                "raisons, decision, plafond) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "RETURNING id",
                (client, montant, grille.version, Jsonb(valeurs), r.score, Jsonb(r.raisons),
                 decision, plafond)).fetchone()
            assert ligne is not None
            emettre(cx, "credit.demande_notee", "demande_credit",
                    {"demande": ligne[0], "client": client, "montant": montant,
                     "score": r.score, "decision": decision, "version": grille.version})
        return Decision(ligne[0], decision, r.score, plafond, r.raisons)

    def demandes_de(self, client: str) -> list[dict[str, Any]]:
        with self.reserve.connection() as cx:
            lignes = cx.execute("SELECT id, montant, decision, plafond, raisons, cree_le "
                                "FROM demandes_credit WHERE client = %s ORDER BY id",
                                (client,)).fetchall()
        return [{"demande": i, "montant": m, "decision": d, "plafond": p, "raisons": r,
                 "le": c.isoformat()} for i, m, d, p, r, c in lignes]
