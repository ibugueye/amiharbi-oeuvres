"""donnees_modeles.py - jeux de données simulés de la partie III."""
import numpy as np
import pandas as pd

# Veilles et jours de fête 2025 (dates approximatives)
FETES_2025 = ["2025-03-28", "2025-03-29", "2025-03-30",     # Korité
              "2025-06-04", "2025-06-05", "2025-06-06",     # Tabaski
              "2025-07-04", "2025-07-05",                   # Tamkharit
              "2025-08-11", "2025-08-12"]                   # Magal


def marche_thiof(graine=10):
    """Une ligne par jour de 2025 : thiof débarqué et prix au marché."""
    rng = np.random.default_rng(graine)
    jours = pd.date_range("2025-01-01", "2025-12-31")
    n = len(jours)
    froide = jours.month.isin([12, 1, 2, 3, 4, 5])
    q = np.exp(rng.normal(np.log(1.2) + 0.25 * froide, 0.35, n))
    fete = jours.isin(pd.to_datetime(FETES_2025))
    weekend = jours.dayofweek >= 5
    log_prix = (np.log(4500) - 0.35 * np.log(q / 1.2) + 0.18 * fete
                + 0.05 * weekend + rng.normal(0, 0.08, n))
    return pd.DataFrame({
        "date": jours, "mois": jours.month,
        "saison": np.where(froide, "froide", "chaude"),
        "weekend": weekend, "fete": fete,
        "quantite_t": q.round(3),
        "prix_kg": (np.exp(log_prix) / 25).round() * 25,
    })


def microcredits(n=1500, graine=11):
    """Prêts accordés à des pêcheurs et mareyeuses ; défaut de paiement."""
    rng = np.random.default_rng(graine)
    activite = rng.choice(["ligne", "filet", "casier", "mareyage"], n,
                          p=[0.35, 0.2, 0.15, 0.3])
    revenu = np.exp(rng.normal(np.log(180), 0.5, n))      # milliers FCFA
    montant = np.exp(rng.normal(np.log(300), 0.6, n))     # milliers FCFA
    anciennete = rng.integers(0, 16, n)                   # années
    mobile = rng.random(n) < 0.6
    eta = (-1.6 - 0.9 * np.log(revenu / 180) + 0.8 * np.log(montant / 300)
           - 0.08 * anciennete - 0.5 * mobile
           + 0.4 * (activite == "casier"))
    defaut = rng.random(n) < 1 / (1 + np.exp(-eta))
    return pd.DataFrame({
        "activite": activite, "revenu_k": revenu.round(0),
        "montant_k": (montant / 5).round() * 5,
        "anciennete": anciennete, "mobile_money": mobile,
        "defaut": defaut.astype(int),
    })


def pannes_moteur(n=300, graine=12):
    """Nombre de pannes de moteur par pirogue sur une année."""
    rng = np.random.default_rng(graine)
    age = rng.integers(0, 13, n)                          # années
    heures = np.clip(rng.normal(1200, 300, n), 400, None).round(-1)
    entretien = rng.random(n) < 0.5
    mu = heures / 1000 * np.exp(-0.6 + 0.12 * age - 0.5 * entretien)
    lam = mu * rng.gamma(shape=3, scale=1 / 3, size=n)    # hétérogénéité
    return pd.DataFrame({"age_moteur": age, "heures": heures,
                         "entretien": entretien,
                         "pannes": rng.poisson(lam)})


def tonnage_mensuel(graine=13):
    """Tonnage débarqué à Ngor chaque mois, de 2014 à 2025."""
    rng = np.random.default_rng(graine)
    dates = pd.date_range("2014-01-01", "2025-12-01", freq="MS")
    n = len(dates)
    t = np.arange(n)
    saison = 0.25 * np.cos(2 * np.pi * (dates.month - 2) / 12)
    tendance = np.log(380) - 0.004 * t
    e = np.zeros(n)
    for i in range(1, n):
        e[i] = 0.5 * e[i - 1] + rng.normal(0, 0.08)
    return pd.Series(np.exp(tendance + saison + e).round(1), index=dates,
                     name="tonnes")
