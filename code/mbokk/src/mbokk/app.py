"""Point d'entrée de l'API : assemble les domaines."""
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse, PlainTextResponse
from psycopg_pool import ConnectionPool

from mbokk import journal
from mbokk.acces.api import Acces
from mbokk.acces.http import routeur as routeur_acces
from mbokk.avances.api import Avances
from mbokk.avances.http import routeur as routeur_avances
from mbokk.backoffice.api import Backoffice
from mbokk.backoffice.http import routeur as routeur_restitutions
from mbokk.base import migrations_en_attente, ouvrir_reserve
from mbokk.canaux.api import MenuUssd
from mbokk.canaux.http import routeur as routeur_canaux
from mbokk.cartes.api import Cartes, SimulateurProcesseur
from mbokk.cartes.http import routeur as routeur_cartes
from mbokk.cellules import PROFILS, ProfilCellule, verifier
from mbokk.conformite.api import Reclamations
from mbokk.conformite.http import routeur as routeur_reclamations
from mbokk.credit.api import Credit
from mbokk.credit.http import routeur as routeur_credit
from mbokk.donnees.api import SourceEntrepot
from mbokk.grand_livre.api import GrandLivre
from mbokk.grand_livre.http import routeur as routeur_grand_livre
from mbokk.paiements.api import (
    ConfigRail,
    Paiements,
    simulateur_gimacpay,
    simulateur_pispi,
    simulateur_sepa_instant,
)
from mbokk.paiements.http import routeur as routeur_paiements
from mbokk.portefeuilles.api import Portefeuilles, frais_pispi, grille
from mbokk.portefeuilles.http import routeur as routeur_portefeuilles
from mbokk.reglages import Reglages
from mbokk.surveillance.api import Metriques, indicateurs_base, intergiciel
from mbokk.tontine.api import Tontines
from mbokk.tontine.http import routeur as routeur_tontine


def creer_app(reglages: Reglages | None = None, reserve: ConnectionPool | None = None) -> FastAPI:
    reglages = reglages or Reglages.depuis_environnement()
    journal.configurer(reglages.niveau_journal)
    profil = profil_verifie(reglages)

    @asynccontextmanager
    async def cycle_de_vie(app: FastAPI) -> AsyncIterator[None]:
        r = reserve or ouvrir_reserve(reglages.url_base)
        app.state.reserve = r
        app.state.reglages = reglages
        app.state.grand_livre = GrandLivre(r, fuseau=profil.fuseau)
        app.state.profil = profil
        app.state.portefeuilles = Portefeuilles(r, app.state.grand_livre,
                                                reglages.secret_devis.encode(),
                                                indicatif=profil.indicatif,
                                                devise=reglages.devise)
        app.state.tontines = Tontines(r, app.state.grand_livre, app.state.portefeuilles)
        app.state.acces = Acces(r, app.state.portefeuilles, reglages.secret_devis.encode())
        app.state.ussd = MenuUssd(r, app.state.portefeuilles, app.state.acces,
                                  app.state.tontines)
        app.state.paiements = Paiements(r, app.state.grand_livre, app.state.portefeuilles,
                                        preparer_cellule(app.state.grand_livre, reglages),
                                        reglages.secret_devis.encode())
        app.state.cartes = Cartes(r, app.state.grand_livre, app.state.portefeuilles,
                                  SimulateurProcesseur(), pays=reglages.zone,
                                  devise=reglages.devise)
        pf, tontines = app.state.portefeuilles, app.state.tontines
        app.state.credit = Credit(r, SourceEntrepot(r, reglages.cle_pseudo.encode(),
                                                    lambda cid: pf.client(cid).compte,
                                                    tontines.retards))
        app.state.backoffice = Backoffice(r, app.state.grand_livre, pf)
        app.state.reclamations = Reclamations(r, app.state.backoffice)
        app.state.avances = Avances(r, app.state.grand_livre, pf, devise=reglages.devise)
        yield
        if reserve is None:
            r.close()

    app = FastAPI(title="Mbokk", version="0.1.0", lifespan=cycle_de_vie)

    @app.get("/sante")
    def sante() -> dict[str, str]:
        with app.state.reserve.connection() as cx:
            cx.execute("SELECT 1")
        return {"etat": "ok", "zone": reglages.zone}

    metriques = Metriques()
    app.state.metriques = metriques
    app.middleware("http")(intergiciel(metriques))

    @app.get("/metriques", include_in_schema=False)
    def publier_metriques() -> PlainTextResponse:
        """Pour l'outil de collecte, sur le réseau interne seulement (chapitre 20)."""
        with app.state.reserve.connection() as cx:
            base = indicateurs_base(cx)
        return PlainTextResponse(metriques.texte(base))

    @app.get("/pret")
    def pret() -> JSONResponse:
        """Prête à recevoir du trafic ? Base joignable ET schéma à jour (chapitre 19).
        /sante dit seulement que le processus vit ; /pret dit qu'on peut lui envoyer
        des clientes."""
        try:
            with app.state.reserve.connection(timeout=2) as cx:
                en_attente = migrations_en_attente(cx)
        except Exception:
            return JSONResponse({"pret": False, "raison": "base injoignable"}, status_code=503)
        if en_attente:
            return JSONResponse({"pret": False, "raison": "migrations en attente",
                                 "migrations": en_attente}, status_code=503)
        return JSONResponse({"pret": True, "version": os.environ.get("MBOKK_VERSION", "dev")})

    app.include_router(routeur_acces)
    app.include_router(routeur_grand_livre)
    app.include_router(routeur_portefeuilles)
    app.include_router(routeur_paiements)
    app.include_router(routeur_cartes)
    app.include_router(routeur_tontine)
    app.include_router(routeur_canaux)
    app.include_router(routeur_credit)
    app.include_router(routeur_restitutions)
    app.include_router(routeur_reclamations)
    app.include_router(routeur_avances)
    if reglages.demo:
        from mbokk.demo import routeur as routeur_demo  # jamais chargé en production
        app.include_router(routeur_demo)
    return app


def profil_verifie(reglages: Reglages) -> ProfilCellule:
    """La cellule ne démarre que si son profil est complet et cohérent (chapitre 24)."""
    profil = PROFILS.get(reglages.zone)
    if profil is None:
        raise RuntimeError(f"Aucun profil de cellule pour la zone {reglages.zone}")
    if profil.devise != reglages.devise:
        raise RuntimeError(f"La zone {reglages.zone} tient ses comptes en {profil.devise}, "
                           f"pas en {reglages.devise}")
    problemes = verifier(profil)
    if problemes:
        raise RuntimeError("Cellule incomplète : " + " ; ".join(problemes))
    return profil


def preparer_cellule(livre: GrandLivre, reglages: Reglages) -> dict[str, ConfigRail]:
    """Ouvre les comptes internes de la cellule (sans effet s'ils existent) et ses rails.

    Ici, des simulateurs. En production, les connecteurs réels, avec leurs certificats
    et leurs clés lus dans le coffre à secrets (chapitre 19)."""
    for code, nature in PROFILS[reglages.zone].comptes_internes():
        livre.ouvrir_compte(code, code, reglages.devise, nature)
    cle = reglages.secret_devis.encode()
    if reglages.zone == "SN":
        return {"PISPI": ConfigRail(simulateur_pispi(cle), "PISPI-XOF", "TRANSIT-XOF",
                                    lambda m, c, j: frais_pispi(m, c, grille(j)))}
    if reglages.zone == "CM":
        return {"GIMACPAY": ConfigRail(simulateur_gimacpay(cle), "GIMAC-XAF", "TRANSIT-XAF",
                                       lambda m, c, j: m * 5 // 1000)}
    return {"SEPA_INST": ConfigRail(simulateur_sepa_instant(cle), "SEPA-EUR", "TRANSIT-EUR",
                                    lambda m, c, j: 0)}
