"""donnees_kerjen.py - données simulées de Kër Jën SA (mareyage, Ngor)."""
from functools import lru_cache

import numpy as np
import pandas as pd

PRODUITS = pd.DataFrame({
    "produit": ["thiof", "dorade", "capitaine", "sole", "carpe rouge",
                "poulpe", "crevette", "sardinelle", "yaboy", "maquereau",
                "seiche", "langouste"],
    "famille": ["noble", "noble", "noble", "noble", "noble", "céphalopode",
                "crustacé", "pélagique", "pélagique", "pélagique",
                "céphalopode", "crustacé"],
    "achat_kg": [4200, 2300, 3200, 3800, 2600, 2800, 6000, 350, 300, 800,
                 2400, 12000],
    "vente_kg": [5200, 2900, 4000, 4800, 3300, 3600, 7800, 500, 450, 1100,
                 3100, 15000],
    "conservation_j": [3, 3, 3, 3, 3, 4, 2, 1, 1, 2, 4, 2],
}).set_index("produit")

SEGMENTS = {          # nb clients, commandes/semaine, kg médian par ligne
    "restaurant": (90, 3.0, 6.0),
    "hôtel": (25, 4.0, 18.0),
    "poissonnerie": (60, 5.0, 30.0),
    "particulier": (110, 0.8, 1.8),
    "export": (15, 1.0, 120.0),
}
ZONES = ["Ngor", "Almadies", "Ouakam", "Yoff", "Mermoz", "Point E",
         "Plateau"]
FETES = pd.to_datetime([
    "2024-04-08", "2024-04-09", "2024-06-15", "2024-06-16", "2024-07-15",
    "2024-08-22", "2024-12-24", "2024-12-31", "2025-03-28", "2025-03-29",
    "2025-06-05", "2025-06-06", "2025-07-04", "2025-08-12", "2025-12-24",
    "2025-12-31"])                                   # dates approximatives


def clients(graine=1):
    rng = np.random.default_rng(graine)
    lignes = []
    k = 0
    for seg, (n, freq, _) in SEGMENTS.items():
        for _ in range(n):
            k += 1
            lignes.append({
                "client": f"C{k:03d}", "segment": seg,
                "zone": rng.choice(ZONES, p=[.2, .2, .15, .15, .1, .1, .1]),
                "freq_semaine": round(freq * np.exp(rng.normal(0, .4)), 2),
                "sensibilite_prix": round(rng.uniform(0.2, 1.5), 2),
                "debut": pd.Timestamp("2024-01-01")
                + pd.Timedelta(days=int(rng.choice([0, 0, 0,
                                                    rng.integers(0, 500)]))),
            })
    df = pd.DataFrame(lignes).set_index("client")
    # attrition : chaque client a un risque mensuel de départ
    base = {"restaurant": .025, "hôtel": .012, "poissonnerie": .015,
            "particulier": .05, "export": .02}
    risque = np.array([base[s] for s in df["segment"]]) * \
        np.exp(0.8 * (df["sensibilite_prix"] - 0.85))
    duree = rng.geometric(np.clip(risque, 0.001, 0.5)) * 30   # jours
    df["fin"] = df["debut"] + pd.to_timedelta(duree, unit="D")
    df["risque_mensuel"] = risque.round(4)
    return df


def ventes(graine=2):
    """Lignes de commande propres, 2024-2025."""
    return _ventes(graine).copy()


@lru_cache(maxsize=2)
def _ventes(graine):
    rng = np.random.default_rng(graine)
    cl = clients()
    jours = pd.date_range("2024-01-01", "2025-12-31")
    prod = PRODUITS.index.to_numpy()
    # préférences : pélagiques pour poissonneries/particuliers, nobles
    # pour restaurants et hôtels
    pref = {
        "restaurant": [8, 5, 6, 4, 4, 4, 4, 1, 1, 1, 2, 1],
        "hôtel": [8, 6, 6, 5, 4, 3, 5, 1, 1, 1, 2, 2],
        "poissonnerie": [4, 4, 3, 2, 3, 3, 2, 8, 7, 5, 2, 0.3],
        "particulier": [5, 5, 3, 2, 3, 3, 3, 4, 3, 3, 2, 0.5],
        "export": [6, 4, 2, 3, 2, 6, 3, 0.2, 0.2, 1, 5, 4],
    }
    pref = {s: np.array(v) / np.sum(v) for s, v in pref.items()}
    q_med = {s: v[2] for s, v in SEGMENTS.items()}
    lignes = []
    cid = cl.index.to_numpy()
    seg = cl["segment"].to_numpy()
    freq = cl["freq_semaine"].to_numpy()
    sens = cl["sensibilite_prix"].to_numpy()
    debut, fin = cl["debut"].to_numpy(), cl["fin"].to_numpy()
    for jour in jours:
        froide = jour.month in (12, 1, 2, 3, 4, 5)
        fete = jour in FETES or (jour + pd.Timedelta(days=1)) in FETES
        tourisme = 1.3 if jour.month in (12, 1, 2, 7, 8) else 1.0
        dow = jour.dayofweek
        f_jour = 1.25 if dow in (4, 5) else (0.4 if dow == 6 else 1.0)
        # niveau de prix du jour : bas quand la pêche est abondante
        niveau = np.exp(rng.normal(-0.06 if froide else 0.06, 0.06))
        actif = (debut <= np.datetime64(jour)) & (fin > np.datetime64(jour))
        p_cmd = freq / 7 * f_jour * (1.6 if fete else 1.0)
        p_cmd = p_cmd * np.where(np.isin(seg, ["restaurant", "hôtel"]),
                                 tourisme, 1.0)
        p_cmd = p_cmd * niveau ** (-sens)          # sensibilité au prix
        # désengagement progressif dans les 75 jours précédant un départ
        reste = (fin - np.datetime64(jour)) / np.timedelta64(75, "D")
        p_cmd = p_cmd * np.clip(reste, 0.2, 1.0)
        passe = actif & (rng.random(cid.size) < np.clip(p_cmd, 0, 0.95))
        for i in np.flatnonzero(passe):
            n_lig = 1 + rng.poisson(0.8)
            choix = rng.choice(prod.size, size=min(n_lig, 4), replace=False,
                               p=pref[seg[i]])
            for j in choix:
                q = q_med[seg[i]] * np.exp(rng.normal(0, 0.5))
                q *= 1.4 if fete else 1.0
                prix = PRODUITS["vente_kg"].iloc[j] * niveau \
                    * (1.12 if fete else 1.0) * np.exp(rng.normal(0, .04))
                lignes.append((jour, cid[i], prod[j], round(q, 1),
                               int(round(prix / 25) * 25)))
    df = pd.DataFrame(lignes, columns=["date", "client", "produit", "kg",
                                       "prix_kg"])
    df.insert(0, "commande", (df["date"].dt.strftime("%y%m%d") + "-"
                              + df["client"]))
    return df


def ventes_brutes(graine=3):
    """Export brut du logiciel de caisse, avec les défauts habituels."""
    rng = np.random.default_rng(graine)
    v = ventes().copy()
    n = len(v)
    brut = v.copy()
    brut["produit"] = brut["produit"].astype(object)
    # orthographes variables des produits
    var = rng.random(n)
    brut.loc[var < 0.04, "produit"] = brut.loc[var < 0.04, "produit"] \
        .str.upper()
    brut.loc[(var >= 0.04) & (var < 0.07), "produit"] = \
        brut.loc[(var >= 0.04) & (var < 0.07), "produit"].str.capitalize() \
        + " "
    brut.loc[brut["produit"].str.strip().str.lower() == "thiof", "produit"] \
        = np.where(rng.random((brut["produit"].str.strip().str.lower()
                               == "thiof").sum()) < 0.1, "Thiof (mérou)",
                   brut.loc[brut["produit"].str.strip().str.lower()
                            == "thiof", "produit"])
    # prix manquants, quantités négatives (retours mal saisis), grammes
    brut["prix_kg"] = brut["prix_kg"].astype(float)
    brut.loc[rng.random(n) < 0.006, "prix_kg"] = np.nan
    neg = rng.random(n) < 0.002
    brut.loc[neg, "kg"] = -brut.loc[neg, "kg"]
    gram = rng.random(n) < 0.001
    brut.loc[gram, "kg"] = brut.loc[gram, "kg"] * 1000
    # identifiants clients avec espaces
    esp = rng.random(n) < 0.01
    brut.loc[esp, "client"] = " " + brut.loc[esp, "client"]
    # doublons (double validation en caisse)
    dup = brut.sample(frac=0.012, random_state=7)
    brut = pd.concat([brut, dup])
    # quelques dates saisies dans le futur
    fut = brut.sample(12, random_state=8).index
    brut.loc[fut, "date"] = pd.Timestamp("2027-01-15")
    brut = brut.sample(frac=1, random_state=9).reset_index(drop=True)
    brut["date"] = brut["date"].dt.strftime("%d/%m/%Y")
    return brut


def panel_points_de_vente(n=40, graine=4):
    """Points de vente du réseau régional : scores D, A, H et performance."""
    rng = np.random.default_rng(graine)
    D = np.clip(rng.beta(4, 3, n), 0.15, 1)      # qualité des données
    A = np.clip(0.5 * D + 0.5 * rng.beta(2, 3, n), 0.1, 1)  # analytique
    H = np.clip(rng.beta(4, 2.5, n), 0.15, 1)    # expertise humaine
    marge = 18 * D**0.35 * A**0.45 * H**0.30 * np.exp(rng.normal(0, .08, n))
    return pd.DataFrame({
        "point_de_vente": [f"PV{k:02d}" for k in range(1, n + 1)],
        "D": D.round(3), "A": A.round(3), "H": H.round(3),
        "marge_pct": marge.round(2)}).set_index("point_de_vente")
