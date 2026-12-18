"""Code du chapitre 07-prediction - Le modèle AMIHARBI (Amiharbi Gueye)."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

pd.set_option("display.width", 78)

from previsions_kerjen import table_prevision, ajuster, DEBUT_TEST

d = table_prevision()
print(f"{len(d)} lignes produit-jour, du {d['date'].min():%d/%m/%Y}"
      f" au {d['date'].max():%d/%m/%Y}")
print(f"apprentissage avant le {DEBUT_TEST:%d/%m/%Y},"
      f" test sur les six derniers mois")
p = ajuster(d, quantiles=(0.1, 0.5, 0.9))
print(p[["date", "produit", "kg", "reference", "gb_q10", "gb_q50",
         "gb_q90"]].head().round(1))

def wape(y, yhat):
    return np.abs(y - yhat).sum() / y.sum()

res = pd.DataFrame({
    m: [wape(p["kg"], p[m]),
        (p[m] - p["kg"]).sum() / p["kg"].sum()]
    for m in ["reference", "lineaire", "gb_q50"]},
    index=["WAPE", "biais"]).T
print(res.round(3))
par_produit = p.groupby("produit").apply(
    lambda g: pd.Series({"référence": wape(g["kg"], g["reference"]),
                         "boosting": wape(g["kg"], g["gb_q50"])}),
    include_groups=False)
print(par_produit.round(3).sort_values("boosting"))

t = p[p["produit"] == "thiof"].set_index("date")
fig, ax = plt.subplots(figsize=(6.2, 2.9))
ax.fill_between(t.index, t["gb_q10"], t["gb_q90"], color="#257de0",
                alpha=0.2, lw=0)
ax.plot(t.index, t["gb_q50"], lw=1, color="#257de0")
ax.plot(t.index, t["kg"], ".", ms=2.5, color="#333333")
ax.set_ylabel("kg de thiof")
couv = ((p["kg"] >= p["gb_q10"]) & (p["kg"] <= p["gb_q90"])).mean()
print(f"part des jours dans l'intervalle 10-90 % : {couv:.1%}"
      " (cible 80 %)")

from tables_kerjen import table_attrition
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score

T = table_attrition()
T["log_recence"] = np.log1p(T["recence_j"])
T["log_ecart"] = np.log(T["ecart_moyen_j"])
T["log_ca"] = np.log(T["ca_total"])
T["log_tendance"] = np.log(T["tendance"])
T["particulier"] = (T["segment"] == "particulier").astype(int)
X_COLS = ["log_recence", "log_ecart"]                 # modèle simple
X_TOUT = ["log_recence", "log_ecart", "nb_commandes", "log_ca",
          "log_tendance", "nb_produits", "part_noble", "particulier"]
appr = T[T["date_ref"] < "2025-04-01"]
test = T[T["date_ref"] >= "2025-04-01"].copy()
print(f"apprentissage : {len(appr)} situations, {appr['parti'].sum()}"
      f" départs | test : {len(test)} situations,"
      f" {test['parti'].sum()} départs")

logit = make_pipeline(StandardScaler(),
                      LogisticRegression(max_iter=1000))
logit.fit(appr[X_COLS], appr["parti"])
gbc = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05,
                                     max_depth=3, random_state=0)
gbc.fit(appr[X_TOUT], appr["parti"])
test["p_logit"] = logit.predict_proba(test[X_COLS])[:, 1]
test["p_gb"] = gbc.predict_proba(test[X_TOUT])[:, 1]
for nom, col in [("récence seule", "recence_j"),
                 ("logistique, 2 variables", "p_logit"),
                 ("boosting, 8 variables", "p_gb")]:
    print(f"{nom:22s} AUC = {roc_auc_score(test['parti'], test[col]):.3f}")

coefs = pd.Series(logit[-1].coef_[0], index=X_COLS).sort_values()
print("coefficients standardisés de la régression logistique :")
print(coefs.round(2).to_string())

ordre = test.sort_values("p_logit", ascending=False)
gain = ordre["parti"].cumsum() / ordre["parti"].sum()
part = np.arange(1, len(ordre) + 1) / len(ordre)
fig, ax = plt.subplots(figsize=(4.2, 3.4))
ax.plot(np.r_[0, part], np.r_[0, gain], lw=2)
ax.plot([0, 1], [0, 1], color="#9a9a9a", ls="--", lw=0.8)
ax.set_xlabel("part des clients contactés")
ax.set_ylabel("part des départs atteints")
ax.set_aspect("equal")
for q in [0.05, 0.10, 0.20]:
    k = int(q * len(ordre))
    print(f"en contactant les {q:.0%} les plus à risque, on atteint"
          f" {ordre['parti'].iloc[:k].sum() / ordre['parti'].sum():.0%}"
          " des départs")

test["classe_risque"] = pd.cut(test["p_logit"], [0, 0.01, 0.05, 0.2, 1],
                               labels=["<1 %", "1-5 %", "5-20 %", ">20 %"])
cal = test.groupby("classe_risque", observed=True).agg(
    situations=("parti", "size"), prevu=("p_logit", "mean"),
    observe=("parti", "mean"))
print(cal.round(3))

plt.show()
