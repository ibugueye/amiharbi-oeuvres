# ─────────────────────────────────────────────────────────────────
# Code 41 / Secteur 3 — Python 3
# [★  EXERCICE CORRIGÉ]  Resolution PuLP + interpretation duale
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  1 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

from pulp import *
import pandas as pd

prob = LpProblem('PME_Agroalimentaire', LpMaximize)
C = LpVariable('Confiture', lowBound=0)
J = LpVariable('Jus', lowBound=0)
S = LpVariable('Sauce', lowBound=0)

prob += 12*C + 8*J + 15*S, 'Marge_totale'
c_fruits  = prob += 2*C + 1*J + 3*S <= 480, 'Fruits'
c_main    = prob += 1*C + 0.5*J + 1.5*S <= 200, 'Main_oeuvre'
c_cond    = prob += 1*C + 1*J + 1*S <= 300, 'Conditionnement'

prob.solve(PULP_CBC_CMD(msg=0))

print(f'Statut : {LpStatus[prob.status]}')
print(f'Confiture : {C.value():.0f} unites')
print(f'Jus       : {J.value():.0f} unites')
print(f'Sauce     : {S.value():.0f} unites')
print(f'Marge max : {value(prob.objective):,.0f} euros')
print()
print('Prix duaux (valeur marginale des ressources) :')
for nom, contrainte in
[('Fruits',c_fruits),('Main-oeuvre',c_main),('Condi…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    print(f'  {nom:20s}: {contrainte.pi:.4f} euros / unite supplementaire')
 # Reponse 1c : simulation +10 kg fruits prob2 = LpProblem('PME_Agro_v2', LpMaximize) C2 = LpVariable('Confiture', lowBound=0) J2 = LpVariable('Jus', lowBound=0) S2 = LpVariable('Sauce', lowBound=0) prob2 += 12*C2 + 8*J2 + 15*S2 prob2 += 2*C2 + J2 + 3*S2 <= 490  # +10 kg prob2 += C2 + 0.5*J2 + 1.5*S2 <= 200 prob2 += C2 + J2 + S2 <= 300 prob2.solve(PULP_CBC_CMD(msg=0)) gain = value(prob2.objective) - value(prob.objective) print(f'\ Gain si +10 kg fruits : {gain:.2f} euros = 10 x prix_dual_fruits')
