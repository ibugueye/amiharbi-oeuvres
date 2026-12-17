"""Mesure grossière du débit du grand livre. Usage : python scripts/mesurer.py URL

Attention : ce script vide la base indiquée. Ne le lancez que sur une base de test."""
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import psycopg

from mbokk.base import migrer, ouvrir_reserve
from mbokk.grand_livre.api import GrandLivre, Ligne

N_CLIENTS, N_ENVOIS, FILS = 200, 4_000, 8


def preparer(url: str) -> GrandLivre:
    with psycopg.connect(url, autocommit=True) as cx:
        cx.execute("DROP SCHEMA IF EXISTS entrepot CASCADE")
        cx.execute("DROP SCHEMA public CASCADE")
        cx.execute("CREATE SCHEMA public")
        migrer(cx)
    livre = GrandLivre(ouvrir_reserve(url, taille=FILS))
    livre.ouvrir_compte("CANT-XOF", "Cantonnement", "XOF", "actif")
    livre.ouvrir_compte("FRAIS-XOF", "Frais", "XOF", "produit")
    for i in range(N_CLIENTS):
        livre.ouvrir_compte(f"W-{i}", f"Client {i}", "XOF", "passif", client=True)
        livre.passer(f"init-{i}", "Approvisionnement", [
            Ligne("CANT-XOF", debit=10**9), Ligne(f"W-{i}", credit=10**9)])
    return livre


def mesurer(livre: GrandLivre, nom: str, expediteur: Callable[[int], int]) -> None:
    def envoyer(i: int) -> None:
        de, vers = expediteur(i), (i * 7 + 1) % N_CLIENTS
        if vers == de:
            vers = (vers + 1) % N_CLIENTS
        livre.passer(f"{nom}-{i}", "Envoi", [
            Ligne(f"W-{de}", debit=1_050), Ligne(f"W-{vers}", credit=1_000),
            Ligne("FRAIS-XOF", credit=50)])

    debut = time.perf_counter()
    with ThreadPoolExecutor(max_workers=FILS) as pool:
        list(pool.map(envoyer, range(N_ENVOIS)))
    duree = time.perf_counter() - debut
    print(f"{nom:<28} {N_ENVOIS / duree:7.0f} envois/s")


if __name__ == "__main__":
    livre = preparer(sys.argv[1])
    mesurer(livre, "expéditeurs différents", lambda i: i % N_CLIENTS)
    mesurer(livre, "un seul expéditeur", lambda i: 0)
    print("balance :", livre.balance())
    livre.reserve.close()
