# ─────────────────────────────────────────────────────────────────
# Code 24 / Secteur 1 — Python 3
# [▶  Exemple]  Calcul des ratios financiers en SYSCOHADA
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  14 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import pandas as pd
import numpy as np

# ─── Bilan SYSCOHADA simplifie (montants en FCFA millions) ────
# Les comptes SYSCOHADA different du PCG : classes et formules adaptees

def calculer_ratios_syscohada(bilan: dict, compte_resultat: dict) -> dict:
    # ACTIF
    actif_immob_brut = bilan.get('immo_incorporelles',0) +
bilan.get('immo…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    amortissements   = bilan.get('amortissements_provisions',0)
    actif_immob_net  = actif_immob_brut - amortissements
    actif_circulant  = bilan.get('stocks',0) + bilan.get('creances_clients…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    tresorerie_actif = bilan.get('tresorerie_actif',0)
    total_actif      = actif_immob_net + actif_circulant + tresorerie_actif

    # PASSIF
    capitaux_propres = bilan.get('capital',0) + bilan.get('reserves',0) + …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    dettes_financieres_lt = bilan.get('emprunts_lt',0)
    dettes_circulantes    = bilan.get('dettes_fournisseurs',0) + bilan.get…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    tresorerie_passif     = bilan.get('concours_bancaires',0)

    # COMPTE DE RESULTAT SYSCOHADA
    ca_net          = compte_resultat.get('ca_net',0)
    achats_marchand = compte_resultat.get('achats_marchandises',0)
    variation_stocks= compte_resultat.get('variation_stocks',0)
    marge_brute_march = ca_net - achats_marchand + variation_stocks

    # Valeur Ajoutee (SYSCOHADA)
    production_vendue = compte_resultat.get('production_vendue', ca_net)
    consommations_ext = compte_resultat.get('consommations_externes',0)
    valeur_ajoutee   = (marge_brute_march + production_vendue - consommati…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

    # EBE (Excedent Brut d'Exploitation)
    charges_personnel= compte_resultat.get('charges_personnel',0)
    impots_taxes     = compte_resultat.get('impots_taxes',0)
    ebe              = valeur_ajoutee - charges_personnel - impots_taxes

    # RATIOS FINANCIERS ADAPTES SYSCOHADA
    ratios = {}

    # Liquidite
    ratios['liquidite_generale']  = actif_circulant / max(dettes_circulant…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ratios['liquidite_immediate'] = tresorerie_actif / max(dettes_circulan…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ratios['bfr'] = actif_circulant - dettes_circulantes
    ratios['frng']= capitaux_propres + dettes_financieres_lt - actif_immob…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ratios['tresorerie_nette'] = ratios['frng'] - ratios['bfr']

    # Solvabilite
    total_dettes = dettes_financieres_lt + dettes_circulantes + tresorerie…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ratios['autonomie_financiere'] = capitaux_propres / max(total_actif, 1)
    ratios['levier']               = total_dettes / max(capitaux_propres, …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ratios['couverture_immob']     = capitaux_propres / max(actif_immob_ne…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

    # Rentabilite SYSCOHADA
    ratios['taux_marge_brute']    = marge_brute_march / max(ca_net, 1)
    ratios['taux_valeur_ajoutee'] = valeur_ajoutee / max(ca_net, 1)
    ratios['taux_ebe']            = ebe / max(ca_net, 1)
    ratios['roe']                 = compte_resultat.get('resultat_net',0) …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ratios['roa']                 = ebe / max(total_actif, 1)

    # Gestion
    ratios['rotation_stocks']  = ca_net / max(bilan.get('stocks',1), 1)
    ratios['dso_jours']        = bilan.get('creances_clients',0) / max(ca_…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ratios['dpo_jours']        = bilan.get('dettes_fournisseurs',0) / max(…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

    return {k: round(v, 4) for k, v in ratios.items()}
 # ─── Exemple : PME ivoirienne secteur agroalimentaire ───────── bilan_ci = {
    'immo_incorporelles':  50,   'immo_corporelles': 800,
    'immo_financieres'  :  20,   'amortissements_provisions': 320,
    'stocks'            : 280,   'creances_clients': 420,
    'autres_creances'   :  60,   'tresorerie_actif': 90,
    'capital'           : 500,   'reserves': 180,
    'report_nouveau'    :  45,   'emprunts_lt': 250,
    'dettes_fournisseurs': 310,  'dettes_fiscales': 85,
    'autres_dettes_ct'  :  60,   'concours_bancaires': 80,} cr_ci = {
    'ca_net'               : 2400,
    'achats_marchandises'  :  900,
    'variation_stocks'     :   30,
    'production_vendue'    : 1200,
    'consommations_externes':  480,
    'charges_personnel'    :  520,
    'impots_taxes'         :   85,
    'resultat_net'         :  145,}
 ratios = calculer_ratios_syscohada(bilan_ci, cr_ci)
