"""Code du chapitre 06-hybridation - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.formula.api as smf
from tables_kerjen import demande_journaliere

pd.set_option("display.width", 78)
rng = np.random.default_rng(2026)

dem = demande_journaliere()
thiof = dem[dem["produit"] == "thiof"].set_index("date")
y = thiof["kg"]

# algorithme : moyenne du même jour de la semaine, 4 semaines précédentes
algo = sum(y.shift(7 * k) for k in range(1, 5)) / 4

# expert : connaît les fêtes et la saison, mais biaisé et ancré
connait = np.where(thiof["fete"], 1.45, 1.0)
connait = connait * np.where(thiof["tourisme"], 1.08, 0.96)
intuition = algo * connait * np.exp(0.08 + rng.normal(0, 0.18, len(y)))
expert = 0.75 * intuition + 0.25 * y.shift(7)

prev = pd.DataFrame({"reel": y, "algo": algo, "expert": expert,
                     "fete": thiof["fete"]}).dropna()
print(prev.head(8).round(0))

def evaluer(df, cols):
    lignes = {}
    for c in cols:
        e = df[c] - df["reel"]
        lignes[c] = {"WAPE": e.abs().sum() / df["reel"].sum(),
                     "biais": e.sum() / df["reel"].sum(),
                     "RMSE (kg)": np.sqrt((e**2).mean())}
    return pd.DataFrame(lignes).T

print(evaluer(prev, ["algo", "expert"]).round(3))
print("\njours de fête uniquement :")
print(evaluer(prev[prev["fete"]], ["algo", "expert"]).round(3))

appr = prev[prev.index < "2025-01-01"]
test = prev[prev.index >= "2025-01-01"].copy()

reg = smf.ols("reel ~ algo + expert - 1", data=appr).fit()
print("poids estimés sur 2024 :", reg.params.round(3).to_dict())

test["moyenne"] = (test["algo"] + test["expert"]) / 2
test["combinee"] = reg.predict(test)
print(evaluer(test, ["algo", "expert", "moyenne", "combinee"]).round(3))

cal_exp = smf.ols("np.log(reel) ~ np.log(expert)", data=appr).fit()
test["expert_corrige"] = np.exp(cal_exp.predict(test)
                                + cal_exp.mse_resid / 2)
print(f"correction : log(réel) = {cal_exp.params.iloc[0]:.3f}"
      f" + {cal_exp.params.iloc[1]:.3f} log(expert)")
print(evaluer(test, ["expert", "expert_corrige"]).round(3))

test["regle"] = np.where(test["fete"], test["expert_corrige"],
                         test["algo"])
res = evaluer(test, ["algo", "expert", "combinee", "regle"])
print(res.round(3))

fig, ax = plt.subplots(figsize=(6, 2.6))
ordre = res["WAPE"].sort_values()
noms = {"algo": "algorithme seul", "expert": "expert seul",
        "combinee": "combinaison optimale", "regle": "règle ciblée"}
ax.barh([noms[k] for k in ordre.index], ordre.values,
        color=["#00b894" if k in ("regle", "combinee") else "#9ac1ec"
               for k in ordre.index])
ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0%}")
ax.set_xlabel("WAPE (plus petit = meilleur)")
ax.invert_yaxis()

journal = pd.DataFrame({
    "date": test.index, "propose": test["algo"].round(0),
    "retenu": test["regle"].round(0), "reel": test["reel"],
    "motif": np.where(test["fete"], "fête", "aucun")})
ajust = journal[journal["propose"] != journal["retenu"]].copy()
ajust["gain_kg"] = ((ajust["propose"] - ajust["reel"]).abs()
                    - (ajust["retenu"] - ajust["reel"]).abs())
print(f"{len(ajust)} ajustements en 2025, gain moyen sur l'erreur :"
      f" {ajust['gain_kg'].mean():.0f} kg par ajustement")
print(f"part des ajustements qui ont réduit l'erreur :"
      f" {(ajust['gain_kg'] > 0).mean():.0%}")

plt.show()
