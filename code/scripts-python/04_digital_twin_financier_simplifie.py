# ─────────────────────────────────────────────────────────────────
# Code 64 / Secteur 4 — Python 3
# [▶  Exemple]  Digital Twin financier simplifie
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  10 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List

@dataclass
class DigitalTwinFinancier:
    # Parametres structurels de l'entreprise
    ca_initial: float = 10_000_000
    marge_brute: float = 0.42
    couts_fixes: float = 2_500_000
    taux_croissance_base: float = 0.08
    elasticite_prix: float = -1.2
    sensibilite_macro: float = 0.6
    nb_employes: int = 120
    capex_annuel: float = 800_000

    def simuler_scenario(self,
                          scenario: Dict,
                          n_annees: int = 5,
                          n_sim: int = 10_000) -> pd.DataFrame:
        np.random.seed(42)
        results = []

        for sim in range(n_sim):
            ca = self.ca_initial
            dette = scenario.get('dette_initiale', 0)
            capex_acc = 0
            annee_results = {'simulation': sim}

            for an in range(1, n_annees+1):
                # Variables macro (stochastiques)
                pib_growth = np.random.normal(
                    scenario.get('pib_mu', 0.015), 0.03)
                inflation  = np.random.normal(
                    scenario.get('inflation_mu', 0.025), 0.01)
                taux_interet = scenario.get('taux_base', 0.04) + inflation…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

                # Effet du scenario
                ajust_prix = scenario.get('ajust_prix', 0)
                effet_prix  = 1 + ajust_prix + self.elasticite_prix*ajust_…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                croissance  = (self.taux_croissance_base
                              + self.sensibilite_macro*pib_growth
                              + scenario.get('investissement_marketing', 0…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                              + np.random.normal(0, 0.04))

                ca = ca * (1 + croissance) * effet_prix
                marge_b = self.marge_brute + scenario.get('gain_marge', 0)
                marge_b = marge_b - inflation*0.3  # impact cout des intra…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                ebitda  = ca * marge_b - self.couts_fixes * (1+inflation)

                # Investissements et dette
                capex_an = self.capex_annuel * (1 + scenario.get('mult_cap…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                capex_acc += capex_an
                interet  = dette * taux_interet
                dette    = dette + scenario.get('nouvel_emprunt', 0) - ebi…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
                ebit    = ebitda - capex_an*0.15  # amortissement simplifie
                rni     = max(0, ebit - interet) * 0.75  # impot 25%

                annee_results[f'ca_{an}']    = ca
                annee_results[f'ebitda_{an}'] = ebitda
                annee_results[f'rni_{an}']   = rni

            results.append(annee_results)

        return pd.DataFrame(results)
 # Trois scenarios strategiques twin = DigitalTwinFinancier()
 scenarios = {
    'Base':         {},
    'Acceleration': {'investissement_marketing':0.05,'mult_capex':0.5,'det…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'Resilience': {'ajust_prix':0.05,'gain_marge':0.02,'pib_mu':0.005,'i…}  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
 print('=== DIGITAL TWIN — SIMULATION 5 ANS (10 000 scenarios) ===') for nom, scenario in scenarios.items():
    df_sim = twin.simuler_scenario(scenario, n_annees=5, n_sim=10_000)
    ebitda_5 = df_sim['ebitda_5']
    ca_5     = df_sim['ca_5']
    print(f'\ [{nom}]')
    print(f'  CA Annee 5  | P10={ca_5.quantile(.10)/1e6:.1f}M | Median={ca…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    print(f'  EBITDA A.5  | P10={ebitda_5.quantile(.10)/1e6:.1f}M | Median…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    print(f'  Prob EBITDA>0: {(ebitda_5>0).mean():.1%}')
