"""Chapitre 17 : règles, forêt d'isolement et modèle supervisé sur les données synthétiques.

    python exemples/ch17_fraude.py            (environ une minute)"""
import pandas as pd

from mbokk.donnees.synthetiques import Generateur, Parametres
from mbokk.fraude.detection import (
    alertes,
    evaluer,
    isolement,
    raisons,
    score_isolement,
    score_regles,
    score_supervise,
    supervise,
)
from mbokk.fraude.variables import etiqueter, variables_jour


def main() -> None:
    # Plus de fraudes que dans le jeu par défaut, et deux scénarios que les règles ignorent.
    t = Generateur(Parametres(nb_clients=5_000, nb_comptes_de_passage=40, nb_fractionneurs=25,
                              nb_prises_de_controle=40, nb_passages_discrets=40)).tout()
    x = variables_jour(t["operations"], t["clients"])
    f = t["fraude"].assign(debut=pd.to_datetime(t["fraude"]["debut"]))
    coupe = pd.Timestamp("2027-04-20")
    app, test = x[x["jour"] < coupe], x[x["jour"] >= coupe]
    f_app, f_test = f[f["debut"] < coupe], f[f["debut"] >= coupe]
    print(f"{len(x)} comptes-jours ; fraudes : {len(f_app)} avant, {len(f_test)} après le "
          f"{coupe:%d/%m}\n", f_test["scenario"].value_counts().to_string())

    y_app = etiqueter(app, f_app)
    iso, sup = isolement(app), supervise(app, y_app)
    scores = {"règles": score_regles(test), "isolement": score_isolement(iso, test),
              "supervisé": score_supervise(sup, test)}
    print("\nTrois alertes par jour au plus, une par compte et par semaine")
    for nom, s in scores.items():
        a = alertes(test, s, 3, minimum=0.5 if nom == "règles" else float("-inf"))
        ligne = evaluer(a, f_test)
        par_scenario = {sc: evaluer(a, f_test[f_test["scenario"] == sc])["rappel"]
                        for sc in sorted(f_test["scenario"].unique())}
        print(f"{nom:<10}", ligne, par_scenario)

    # Une fraude jamais vue : on retire ses étiquettes de l'apprentissage.
    sans = supervise(app, etiqueter(app, f_app[f_app["scenario"] != "prise_de_controle"]))
    a = alertes(test, score_supervise(sans, test), 3)
    print("\nsupervisé sans exemple de prise de contrôle :",
          evaluer(a, f_test[f_test["scenario"] == "prise_de_controle"]))

    # Le dispositif retenu : toutes les alertes des règles, plus deux par jour des modèles.
    melange = (scores["isolement"].rank(pct=True) + scores["supervisé"].rank(pct=True)) / 2
    combine = pd.concat([alertes(test, scores["règles"], 100, minimum=0.5),
                         alertes(test, melange, 2)]).drop_duplicates(["client", "jour"])
    print("\nrègles + 2 par jour des modèles :", evaluer(combine, f_test),
          f"sur {test['jour'].nunique()} jours")

    cas = f_test[f_test["scenario"] == "prise_de_controle"].iloc[0]
    i = test[(test["client"] == cas["client"]) & (test["jour"] == cas["debut"])].index[0]
    print("\nRaisons pour l'analyste,", cas["client"], f"{cas['debut']:%d/%m} :", raisons(test, i))


if __name__ == "__main__":
    main()
