"""Compter les requêtes de l'API, sans bibliothèque (chapitre 20).

Chaque copie compte ses requêtes par route et par code de réponse, et range leurs
durées dans des tranches. /metriques publie ces compteurs au format texte que lisent
les outils de collecte du marché (format d'exposition de Prometheus). Les tranches
permettent de calculer ensuite, pour toutes les copies ensemble, le 95e centile."""
import re
import secrets
import threading
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable

from starlette.requests import Request
from starlette.responses import Response

from mbokk.journal import requete_id

FORMAT_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

TRANCHES = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)      # secondes


class Metriques:
    def __init__(self) -> None:
        self._verrou = threading.Lock()
        self.requetes: dict[tuple[str, str, int], int] = defaultdict(int)
        self.durees: dict[tuple[str, float], int] = defaultdict(int)
        self.somme: dict[str, float] = defaultdict(float)
        self.nombre: dict[str, int] = defaultdict(int)

    def noter(self, methode: str, route: str, statut: int, duree: float) -> None:
        with self._verrou:
            self.requetes[(methode, route, statut)] += 1
            for t in TRANCHES:
                if duree <= t:
                    self.durees[(route, t)] += 1
            self.somme[route] += duree
            self.nombre[route] += 1

    def texte(self, supplementaires: dict[str, float] | None = None) -> str:
        lignes = ["# TYPE api_requetes_total counter"]
        with self._verrou:
            for (m, r, s), n in sorted(self.requetes.items()):
                lignes.append(f'api_requetes_total{{methode="{m}",route="{r}",statut="{s}"}} {n}')
            lignes.append("# TYPE api_duree_secondes histogram")
            for r in sorted(self.nombre):
                for t in TRANCHES:
                    lignes.append(f'api_duree_secondes_bucket{{route="{r}",le="{t}"}} '
                                  f"{self.durees[(r, t)]}")
                lignes.append(f'api_duree_secondes_bucket{{route="{r}",le="+Inf"}} '
                              f"{self.nombre[r]}")
                lignes.append(f'api_duree_secondes_sum{{route="{r}"}} {self.somme[r]:.6f}')
                lignes.append(f'api_duree_secondes_count{{route="{r}"}} {self.nombre[r]}')
        for nom, valeur in sorted((supplementaires or {}).items()):
            lignes.append(f"mbokk_{nom} {valeur:g}")
        return "\n".join(lignes) + "\n"


def intergiciel(m: Metriques) -> Callable[[Request, Callable[[Request], Awaitable[Response]]],
                                          Awaitable[Response]]:
    async def mesurer(requete: Request,
                      suivant: Callable[[Request], Awaitable[Response]]) -> Response:
        debut = time.perf_counter()
        statut = 500
        # Repris de l'appelant s'il est bien formé (le répartiteur, l'application), créé
        # sinon ; jamais recopié tel quel s'il est bizarre : un journal ne s'injecte pas.
        recu = requete.headers.get("x-requete-id", "")
        rid = recu if FORMAT_ID.match(recu) else secrets.token_hex(8)
        jeton = requete_id.set(rid)
        try:
            reponse = await suivant(requete)
            statut = reponse.status_code
            reponse.headers["X-Requete-Id"] = rid
            return reponse
        finally:
            requete_id.reset(jeton)
            # Le modèle de la route (/v1/paiements/{pid}), pas l'adresse réelle : sinon
            # chaque identifiant créerait sa propre série et ferait exploser la collecte.
            route = getattr(requete.scope.get("route"), "path", "inconnue")
            m.noter(requete.method, route, statut, time.perf_counter() - debut)
    return mesurer
