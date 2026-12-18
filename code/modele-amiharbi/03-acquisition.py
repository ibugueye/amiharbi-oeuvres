"""Code du chapitre 03-acquisition - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from donnees_kerjen import ventes_brutes, ventes, clients

pd.set_option("display.width", 78)
pd.set_option("display.max_columns", 8)

brut = ventes_brutes()
print(brut.shape)
print(brut.dtypes)
print(brut.head())
print("valeurs manquantes par colonne :")
print(brut.isna().sum().to_string())

noms = brut["produit"].value_counts()
print(f"{noms.size} libellés différents pour 12 espèces :")
import textwrap
print(textwrap.fill(" | ".join(noms.index), 76))

print(brut["kg"].describe().round(1))
print(f"quantités négatives : {(brut['kg'] < 0).sum()}")
print(f"lignes strictement identiques : {brut.duplicated().sum()}")
print(f"identifiants clients avec espace : "
      f"{brut['client'].str.startswith(' ').sum()}")
d = pd.to_datetime(brut["date"], format="%d/%m/%Y")
print(f"dates postérieures au 31/12/2025 : {(d > '2025-12-31').sum()}")

CORRESP = {"thiof (mérou)": "thiof"}

def nettoyer(brut):
    journal = {}
    df = brut.copy()
    n0 = len(df)
    # 1. unicité : supprimer les doublons exacts
    df = df.drop_duplicates()
    journal["doublons supprimés"] = n0 - len(df)
    # 2. cohérence : normaliser les libellés et les identifiants
    df["produit"] = df["produit"].str.strip().str.lower().replace(CORRESP)
    df["client"] = df["client"].str.strip()
    journal["libellés produits après normalisation"] = df["produit"].nunique()
    # 3. validité : dates
    df["date"] = pd.to_datetime(df["date"], format="%d/%m/%Y")
    futur = df["date"] > "2025-12-31"
    journal["lignes à date future supprimées"] = int(futur.sum())
    df = df[~futur]
    # 4. validité : signe des quantités
    journal["quantités négatives corrigées"] = int((df["kg"] < 0).sum())
    df["kg"] = df["kg"].abs()
    # 5. exactitude : quantités en grammes, repérées par rapport aux
    #    habitudes de chaque client
    med_client = df.groupby("client")["kg"].transform("median")
    grammes = df["kg"] > 50 * med_client
    journal["quantités en grammes corrigées"] = int(grammes.sum())
    df.loc[grammes, "kg"] = df.loc[grammes, "kg"] / 1000
    # 6. complétude : prix manquants imputés par la médiane du produit
    #    le même mois
    mois = df["date"].dt.to_period("M")
    manquants = df["prix_kg"].isna()
    med = df.groupby([df["produit"], mois])["prix_kg"].transform("median")
    df.loc[manquants, "prix_kg"] = (med[manquants] / 25).round() * 25
    df["prix_imputé"] = manquants
    journal["prix imputés"] = int(manquants.sum())
    df["prix_kg"] = df["prix_kg"].astype(int)
    return df.sort_values(["date", "commande"]).reset_index(drop=True), \
        journal

propre, journal = nettoyer(brut)
for etape, n in journal.items():
    print(f"{etape:40s} {n:6d}")
print(f"lignes finales : {len(propre):,}")

vrai = ventes()
print(f"lignes : nettoyé {len(propre):,} | vrai {len(vrai):,}")
for col in ["kg"]:
    print(f"total {col} : nettoyé {propre[col].sum():,.0f}"
          f" | vrai {vrai[col].sum():,.0f}")
ca_p = (propre["kg"] * propre["prix_kg"]).sum()
ca_v = (vrai["kg"] * vrai["prix_kg"]).sum()
print(f"chiffre d'affaires : écart relatif {ca_p / ca_v - 1:+.4%}")
print(textwrap.fill("produits : " + ", ".join(
    sorted(propre["produit"].unique())), 76))

def score_qualite(df, est_brut):
    n = len(df)
    produits = df["produit"].astype(str)
    if est_brut:
        dates = pd.to_datetime(df["date"], format="%d/%m/%Y")
    else:
        dates = df["date"]
    med = df.groupby("client")["kg"].transform("median")
    return pd.Series({
        "complétude": 1 - df["prix_kg"].isna().mean(),
        "validité": 1 - ((df["kg"] <= 0) | (dates > "2025-12-31")).mean(),
        "cohérence": 1 - (~produits.isin(
            ["thiof", "dorade", "capitaine", "sole", "carpe rouge",
             "poulpe", "crevette", "sardinelle", "yaboy", "maquereau",
             "seiche", "langouste"])).mean(),
        "unicité": 1 - df.duplicated().mean(),
        "exactitude": 1 - (df["kg"].abs() > 50 * med.abs()).mean(),
    })

POIDS = pd.Series({"complétude": 0.2, "validité": 0.2, "cohérence": 0.25,
                   "unicité": 0.2, "exactitude": 0.15})
scores = pd.DataFrame({"brut": score_qualite(brut, True),
                       "nettoyé": score_qualite(propre, False)})
print(scores.round(4))
D_brut, D_propre = (scores.mul(POIDS, axis=0).sum()).round(3)
print(f"score D : brut {D_brut} | nettoyé {D_propre}")

REGLES = {
    "prix manquants (max 2 %)": lambda d: d["prix_kg"].isna().mean() <= 0.02,
    "aucune quantité <= 0": lambda d: (d["kg"] > 0).all(),
    "aucun doublon": lambda d: not d.duplicated().any(),
    "12 espèces exactement": lambda d: d["produit"].nunique() == 12,
}

def controler(df):
    echecs = [nom for nom, regle in REGLES.items() if not regle(df)]
    return "conforme" if not echecs else "REJET\n  - " + "\n  - ".join(echecs)

print("export brut   :", controler(brut))
print("après nettoyage :", controler(propre))
