"""previsions_kerjen.py - prévision de la demande quotidienne par produit."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from tables_kerjen import demande_journaliere

DEBUT_TEST = pd.Timestamp("2025-07-01")
VARS = ["jour_semaine", "mois", "froide", "fete", "tourisme", "lag7",
        "lag14", "lag21", "lag28", "moy28", "code_produit"]


def table_prevision():
    d = demande_journaliere().sort_values(["produit", "date"])
    g = d.groupby("produit")["kg"]
    for k in (7, 14, 21, 28):
        d[f"lag{k}"] = g.shift(k)
    d["moy28"] = g.transform(lambda s: s.shift(1).rolling(28).mean())
    d["reference"] = d[["lag7", "lag14", "lag21", "lag28"]].mean(axis=1)
    d["code_produit"] = d["produit"].astype("category").cat.codes
    for c in ("froide", "fete", "tourisme"):
        d[c] = d[c].astype(int)
    return d.dropna().reset_index(drop=True)


def ajuster(d, quantiles=(0.5,), debut=DEBUT_TEST):
    """Entraîne avant la date debut, prévoit à partir de cette date."""
    appr, test = d[d["date"] < debut], d[d["date"] >= debut]
    out = test[["date", "produit", "kg", "reference", "fete"]].copy()
    # régression linéaire sur log(1 + kg), une indicatrice par produit
    X = pd.get_dummies(d[["produit"]]).astype(float)
    X = X.join(pd.get_dummies(d["jour_semaine"], prefix="j").astype(float))
    X = X.join(d[["fete", "tourisme", "froide"]].astype(float))
    X["log_moy28"] = np.log1p(d["moy28"])
    lin = Ridge(alpha=1.0).fit(X.loc[appr.index], np.log1p(appr["kg"]))
    out["lineaire"] = np.expm1(lin.predict(X.loc[test.index]))
    # gradient boosting, un modèle par quantile demandé
    for q in quantiles:
        gb = HistGradientBoostingRegressor(
            loss="quantile", quantile=q, max_iter=300, learning_rate=0.05,
            categorical_features=[VARS.index("code_produit")],
            random_state=0)
        gb.fit(appr[VARS], appr["kg"])
        out[f"gb_q{int(q * 100)}"] = gb.predict(test[VARS])
    return out
