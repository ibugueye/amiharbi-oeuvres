"""Code du chapitre 13-cas-integral - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd

pd.set_option("display.width", 78)

from systeme_kerjen import fiche_achat, parametres_achat

fiche = fiche_achat("2025-12-24")
print("Fiche d'achat - mercredi 24 décembre 2025 (kg)")
print(fiche.to_string())
print(f"total commandé : {fiche['commande'].sum() / 1000:.1f} t")

print(parametres_achat()["ratio"].round(2).to_string())

from systeme_kerjen import liste_retention

visites = liste_retention("2025-12-23")
print(f"{len(visites)} clients à visiter")
print(visites.head(8).round({"risque": 3, "gain_attendu": -3})
      .to_string())

bilan = pd.DataFrame([
    ("qualité des données (score)", "0,975", "1,000"),
    ("erreur de prévision (WAPE)", "0,37", "0,31"),
    ("taux de perte, espèces nobles", "10,9 %", "7,5 %"),
    ("invendus nobles par trimestre", "18,0 t", "9,4 t"),
    ("score D", "0,50", "0,80"),
    ("score A", "0,27", "0,67"),
    ("score H", "0,73", "0,87"),
], columns=["indicateur", "avant", "après"])
print(bilan.to_string(index=False))
