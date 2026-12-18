"""Code du chapitre 10-impact - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

pd.set_option("display.width", 78)

from recommandation_kerjen import politiques_achat, cout
from donnees_kerjen import PRODUITS

r = politiques_achat()
for c in ["reference", "optimale"]:
    r["cout_" + c] = cout(r[c], r["kg"], r["c_surplus"], r["c_manque"])
NOBLES = PRODUITS.index[PRODUITS["famille"] == "noble"]
r["traite"] = r["produit"].isin(NOBLES)
r["apres"] = r["date"] >= "2025-10-01"
deploye = r["traite"] & r["apres"]
r["cout_observe"] = np.where(deploye, r["cout_optimale"],
                             r["cout_reference"])
r["ca"] = r["kg"] * r["produit"].map(PRODUITS["vente_kg"])
r["mois"] = r["date"].dt.to_period("M")

def taux_perte(x):
    return x["cout_observe"].sum() / x["ca"].sum()

groupes = r.groupby(["traite", "apres"]).apply(taux_perte).unstack()
groupes.index = ["autres espèces", "espèces nobles"]
groupes.columns = ["juil.-sept.", "oct.-déc."]
print((100 * groupes).round(2))

avant_apres = groupes.loc["espèces nobles"].diff().iloc[-1]
did = avant_apres - groupes.loc["autres espèces"].diff().iloc[-1]
print(f"avant/après          : {100 * avant_apres:+.2f} points")
print(f"doubles différences  : {100 * did:+.2f} points")

mensuel = 100 * r.groupby(["mois", "traite"]).apply(taux_perte).unstack()
fig, ax = plt.subplots(figsize=(5.4, 3.0))
x = np.arange(len(mensuel))
ax.plot(x, mensuel[True], marker="o", lw=2, color="#3a6ea5",
        label="espèces nobles")
ax.plot(x, mensuel[False], marker="s", lw=2, color="#c8553d",
        label="autres espèces")
ax.axvline(2.5, color="#555555", ls="--", lw=1)
ax.set_xticks(x, [m.strftime("%b") for m in mensuel.index])
ax.set_ylabel("taux de perte (%)")
ax.legend(frameon=False)
print(mensuel.round(1))

gain = (r.loc[deploye, "cout_reference"]
        - r.loc[deploye, "cout_optimale"]).sum()
ca_deploye = r.loc[deploye, "ca"].sum()
print(f"gain reconstitué, oct.-déc. 2025 : {gain / 1e6:.1f} M FCFA")
print(f"en points de taux de perte       : {-100 * gain / ca_deploye:+.2f}")

INVEST, FONCT_AN = 30.0, 12 * 1.6
gain_an_nobles = 4 * gain / 1e6
print(f"gain annualisé, espèces nobles : {gain_an_nobles:5.1f} M FCFA")
roi = (gain_an_nobles - INVEST - FONCT_AN) / (INVEST + FONCT_AN)
print(f"ROI première année, nobles seules : {roi:+.0%}")

autres = ~r["traite"]
gain_autres = (r.loc[autres, "cout_reference"]
               - r.loc[autres, "cout_optimale"]).sum() / 1e6
gain_an_tout = gain_an_nobles + 2 * gain_autres
print(f"gain annualisé, douze espèces : {gain_an_tout:5.1f} M FCFA")
for application in [1.0, 0.8, 0.6]:
    g = application * gain_an_tout
    roi = (g - INVEST - FONCT_AN) / (INVEST + FONCT_AN)
    print(f"  taux d'application {application:.0%} : ROI {roi:+.0%}")

invendu = lambda c: np.maximum(r.loc[deploye, c]
                               - r.loc[deploye, "kg"], 0).sum() / 1000
print("invendus, espèces nobles, oct.-déc. 2025")
print(f"  ancienne règle : {invendu('reference'):5.1f} t")
print(f"  nouvelle règle : {invendu('optimale'):5.1f} t")

plt.show()
