"""donnees_ngor.py - jeux de données simulés du livre."""
import numpy as np
import pandas as pd

PRIX_MOYEN = {"sardinelle": 400, "thiof": 4500, "dorade": 2500,
              "capitaine": 3500, "poulpe": 3000}          # FCFA/kg
PRISE_MED = {"filet": 450.0, "ligne": 40.0, "casier": 25.0}  # kg
EQUIPAGE = {"filet": (12, 20), "ligne": (3, 6), "casier": (2, 4)}


def debarquements(annee=2025, n_pirogues=40, graine=2026):
    """Une ligne par sortie de pirogue sur une année."""
    rng = np.random.default_rng(graine)
    jours = pd.date_range(f"{annee}-01-01", f"{annee}-12-31")
    engins = rng.choice(["filet", "ligne", "casier"],
                        size=n_pirogues, p=[0.35, 0.50, 0.15])
    lignes = []
    for jour in jours:
        froide = jour.month in (12, 1, 2, 3, 4, 5)
        agitee = rng.random() < (0.12 if froide else 0.06)
        p_sortie = 0.25 if agitee else 0.85
        if jour.dayofweek == 4:              # vendredi : moins de sorties
            p_sortie *= 0.5
        for k in range(n_pirogues):
            if rng.random() > p_sortie:
                continue
            engin = engins[k]
            if engin == "filet":
                espece = "sardinelle"
            elif engin == "casier":
                espece = "poulpe"
            else:
                espece = rng.choice(["thiof", "dorade", "capitaine"],
                                    p=[0.4, 0.35, 0.25])
            mediane = PRISE_MED[engin] * (1.3 if froide else 1.0)
            if engin == "casier" and jour.month in (7, 8, 9, 10):
                mediane *= 1.6                  # saison du poulpe
            prise = mediane * np.exp(rng.normal(0, 0.55))
            prix = PRIX_MOYEN[espece] * np.exp(rng.normal(0, 0.12))
            lo, hi = EQUIPAGE[engin]
            lignes.append({
                "date": jour,
                "mois": jour.month,
                "saison": "froide" if froide else "chaude",
                "mer": "agitée" if agitee else "calme",
                "pirogue": f"NG-{k + 1:02d}",
                "engin": engin,
                "equipage": int(rng.integers(lo, hi + 1)),
                "espece": espece,
                "prise_kg": round(prise, 1),
                "prix_kg": int(round(prix / 25) * 25),
            })
    df = pd.DataFrame(lignes)
    df["valeur_fcfa"] = (df["prise_kg"] * df["prix_kg"]).round(-2)
    return df
