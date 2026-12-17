"""Suspension des sorties de fonds (chapitres 5 et 20).

Partagé par les domaines comme mbokk.evenements : le rapprochement suspend, les
paiements sortants consultent, un responsable lève la suspension après enquête."""
import psycopg


class SortiesSuspendues(Exception):
    pass


def suspendre(cx: psycopg.Connection, motif: str, par: str) -> int:
    ligne = cx.execute("INSERT INTO suspensions(motif, par) VALUES (%s, %s) RETURNING id",
                       (motif, par)).fetchone()
    assert ligne is not None
    return int(ligne[0])


def actives(cx: psycopg.Connection) -> list[tuple[int, str]]:
    return [(i, m) for i, m in cx.execute(
        "SELECT id, motif FROM suspensions WHERE levee_le IS NULL ORDER BY id").fetchall()]


def lever(cx: psycopg.Connection, sid: int, par: str, motif: str) -> None:
    if not motif.strip():
        raise ValueError("motif obligatoire")
    try:
        r = cx.execute("UPDATE suspensions SET levee_le = now(), levee_par = %s, "
                       "motif_levee = %s WHERE id = %s AND levee_le IS NULL",
                       (par, motif, sid))
    except psycopg.errors.CheckViolation:
        raise ValueError("une autre personne doit lever cette suspension") from None
    if r.rowcount != 1:
        raise ValueError(f"suspension {sid} inconnue ou déjà levée")


def exiger_sorties_ouvertes(cx: psycopg.Connection) -> None:
    if actives(cx):
        raise SortiesSuspendues("sorties de fonds suspendues")
