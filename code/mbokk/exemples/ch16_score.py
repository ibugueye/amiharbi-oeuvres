"""Chapitre 16 : construire la grille de score sur les données synthétiques.

    python exemples/ch16_score.py            (environ une minute)

Écrit grilles/synthetique-2027-06.json et affiche les tableaux du chapitre."""
import json
from pathlib import Path

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from mbokk.credit.entrainement import classes, entrainer, mesures, psi, table_de_coupure
from mbokk.credit.grille import Grille
from mbokk.credit.variables import VARIABLES, variables_credit
from mbokk.donnees.synthetiques import Generateur, Parametres

MARGE = 0.02            # 30 jours au plus près de 24 % l'an, taux d'usure des SFD
PERTE = 0.70            # part du montant perdue en cas de défaut (hypothèse)


def main() -> None:
    t = Generateur(Parametres(nb_clients=20_000)).tout()
    demandes = t["prets"].rename(columns={"accorde_le": "jour"})
    x = variables_credit(t["clients"], t["operations"], t["cotisations"], demandes)
    x["jour"] = pd.to_datetime(x["jour"])

    # Hors période : on apprend sur les prêts les plus anciens, on juge sur les suivants.
    coupe = pd.Timestamp("2027-05-21")
    app, test = x[x["jour"] < coupe], x[x["jour"] >= coupe]
    print(f"apprentissage : {len(app)} prêts, défaut {app['defaut'].mean():.1%}")
    print(f"test          : {len(test)} prêts, défaut {test['defaut'].mean():.1%}")

    _, iv = entrainer(app, app["defaut"], VARIABLES, "brouillon")
    print("\nValeur d'information\n", iv.to_string(index=False))
    gardees = list(iv.loc[iv["iv"] >= 0.02, "variable"])
    grille, _ = entrainer(app, app["defaut"], gardees, "synthetique-2027-06")
    Path("grilles").mkdir(exist_ok=True)
    Path("grilles/synthetique-2027-06.json").write_text(json.dumps(grille, indent=1,
                                                                   ensure_ascii=False))
    g = Grille(grille)
    print("\nscore de", *g.bornes_du_score())

    def noter(d: pd.DataFrame) -> pd.Series:
        return pd.Series([g.noter({k: None if pd.isna(r[k]) else float(r[k]) for k in gardees}
                                  ).score for _, r in d.iterrows()], index=d.index)

    s_app, s_test = noter(app), noter(test)
    print("\napprentissage", mesures(app["defaut"], s_app))
    print("test         ", mesures(test["defaut"], s_test))
    gb = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=300,
                                        random_state=0).fit(app[VARIABLES], app["defaut"])
    print("boosting, AUC test", round(roc_auc_score(test["defaut"],
                                                    gb.predict_proba(test[VARIABLES])[:, 1]), 3))

    tranches = pd.cut(s_test, [0, 540, 560, 580, 600, 620, 1_000], right=False)
    print("\nDéfaut par tranche de score (test)\n",
          test.groupby(tranches, observed=True)["defaut"].agg(["count", "mean"]).round(3))
    print("\nTable de coupure (test)\n", table_de_coupure(
        test["defaut"], s_test, test["montant"], MARGE, PERTE,
        list(range(550, 641, 10))).to_string(index=False))

    profils = t["clients"].set_index("client")["profil"]
    test = test.assign(profil=profils.loc[test["client"]].to_numpy(), accepte=s_test >= 590)
    print("\nÀ 590 points, par profil (test)\n",
          test.groupby("profil").agg(prets=("defaut", "size"), defaut=("defaut", "mean"),
                                     acceptes=("accepte", "mean"),
                                     defaut_acceptes=("defaut", lambda d: d[
                                         test.loc[d.index, "accepte"]].mean())).round(3))
    print("\nPSI apprentissage -> test :", round(psi(s_app, s_test, classes(s_app, 10)), 3))


if __name__ == "__main__":
    main()
