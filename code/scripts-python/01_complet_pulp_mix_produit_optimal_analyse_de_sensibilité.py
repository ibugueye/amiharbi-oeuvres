# ─────────────────────────────────────────────────────────────────
# Code 39 / Secteur 1 — Python 3
# [▶  Exemple]  Code Python complet — PuLP : mix produit optimal + analyse de sensibilité
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  9 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# pip install pulp
from pulp import *
import pandas as pd

# ─── Problème : usine de composants électroniques ─────────────
# 3 produits : Circuit A (P1), Module B (P2), Capteur C (P3)
# Ressources : heures machine (480h/sem), matières (800 kg/sem), main-d'oe…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
prob = LpProblem('Mix_Produit_Optimal', LpMaximize)

# Variables de décision (unités produites par semaine)
P1 = LpVariable('Circuit_A',   lowBound=0)
P2 = LpVariable('Module_B',    lowBound=0)
P3 = LpVariable('Capteur_C',   lowBound=0)

# Fonction objectif : maximiser la marge sur coût variable
prob += 45*P1 + 72*P2 + 38*P3, 'Marge_totale'

# Contraintes de ressources
c_machine   = prob += 2.5*P1 + 4.0*P2 + 1.8*P3 <= 480, 'Heures_machine'
c_matieres  = prob += 3.0*P1 + 2.5*P2 + 4.0*P3 <= 800, 'Matieres_premieres'
c_mo        = prob += 1.0*P1 + 1.5*P2 + 0.8*P3 <= 200, 'Main_oeuvre'
c_demande_A = prob += P1 <= 80, 'Demande_max_A'
c_demande_B = prob += P2 <= 60, 'Demande_max_B'

prob.solve(PULP_CBC_CMD(msg=0))

print('=== SOLUTION OPTIMALE ===')
print(f'Statut        : {LpStatus[prob.status]}')
print(f'Circuit A     : {P1.value():.1f} unités/sem')
print(f'Module B      : {P2.value():.1f} unités/sem')
print(f'Capteur C     : {P3.value():.1f} unités/sem')
print(f'Marge totale  : {value(prob.objective):,.0f} €/sem')
print(f'  → Annualisée: {value(prob.objective)*52:,.0f} €/an')

# ─── Analyse duale (prix shadow) ──────────────────────────────
print('\ === ANALYSE DUALE — VALEUR DES CONTRAINTES ===')
contraintes = [
    ('Heures machine',       c_machine,   'h/sem',  'heure machine supplém…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ('Matières premières',   c_matieres,  'kg/sem', 'kg matière supplément…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ('Main-d\'oeuvre',       c_mo,        'h/sem',  'heure MO supplémentai…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ('Demande max Circuit A',c_demande_A, 'u/sem',  'unité de demande A su…] for nom, c, unite, interp in contraintes:  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    pi = c.pi if c.pi else 0
    slack = c.slack if c.slack else 0
    status = 'SATURÉE (goulot)' if abs(slack) < 0.01 else f'Slack = {slack…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    print(f'  {nom:<25}: prix dual = {pi:>8.2f} €/{unite[:6]}  | {status}…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    if abs(pi) > 0.01:
        print(f'    -> Valeur de +1 {unite}: {pi:.2f} € de marge supplémen…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 # ─── Simulation : que se passe-t-il si on ajoute 20h machine ? ─ print('\ === SIMULATION : +20h machine/sem ===') prob2 = prob.copy() # [En pratique : résoudre un nouveau problème avec b₁ = 500] gain_estime = c_machine.pi * 20 if c_machine.pi else 0 print(f'Gain estimé (linéaire) : {gain_estime:,.0f} €/sem = {gain_estime*5… print(f'ROI achat équipement 100k€ : {100000/(gain_estime*52):.1f} ans de …  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
