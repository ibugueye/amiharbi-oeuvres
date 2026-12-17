"""Connexion à PostgreSQL et migrations du schéma."""
import logging
from pathlib import Path

import psycopg
from psycopg_pool import ConnectionPool

DOSSIER_MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"
log = logging.getLogger(__name__)


def ouvrir_reserve(url: str, taille: int = 10) -> ConnectionPool:
    """Réserve de connexions partagée par toute l'application."""
    reserve = ConnectionPool(url, min_size=1, max_size=taille, open=True,
                             kwargs={"autocommit": True})
    reserve.wait()
    return reserve


VERROU_MIGRATIONS = 4_212_026          # nombre arbitraire, propre à Mbokk (chapitre 19)


def migrations_en_attente(cx: psycopg.Connection, dossier: Path = DOSSIER_MIGRATIONS) -> list[str]:
    """Fichiers de migration présents dans le code mais pas encore appliqués à la base."""
    existe = cx.execute("SELECT to_regclass('migrations') IS NOT NULL").fetchone()
    faites = ({nom for (nom,) in cx.execute("SELECT nom FROM migrations")}
              if existe and existe[0] else set())
    return [f.name for f in sorted(dossier.glob("*.sql")) if f.name not in faites]


def migrer(cx: psycopg.Connection, dossier: Path = DOSSIER_MIGRATIONS) -> list[str]:
    """Applique, dans l'ordre, les fichiers de migration pas encore appliqués.

    Un verrou consultatif garantit qu'une seule copie migre à la fois : si deux copies
    démarrent ensemble, la seconde attend, puis ne trouve plus rien à faire."""
    cx.execute("SELECT pg_advisory_lock(%s)", (VERROU_MIGRATIONS,))
    try:
        cx.execute("CREATE TABLE IF NOT EXISTS migrations ("
                   " nom text PRIMARY KEY, appliquee_le timestamptz NOT NULL DEFAULT now())")
        appliquees = []
        for nom in migrations_en_attente(cx, dossier):
            with cx.transaction():
                cx.execute((dossier / nom).read_text(encoding="utf-8"))
                cx.execute("INSERT INTO migrations(nom) VALUES (%s)", (nom,))
            log.info("migration appliquée", extra={"contexte": {"fichier": nom}})
            appliquees.append(nom)
        return appliquees
    finally:
        cx.execute("SELECT pg_advisory_unlock(%s)", (VERROU_MIGRATIONS,))


if __name__ == "__main__":
    from mbokk.reglages import Reglages
    with psycopg.connect(Reglages.depuis_environnement().url_base, autocommit=True) as cx:
        print("\n".join(migrer(cx)) or "Base à jour.")
