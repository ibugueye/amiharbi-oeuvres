"""Chapitre 23 : cohortes et liquidité des agents sur les données synthétiques.

    python exemples/ch23_lancement.py      (une à deux minutes)"""
from datetime import date

from mbokk.donnees.cohortes import courbe, retention
from mbokk.donnees.synthetiques import Generateur, Parametres
from mbokk.reseau.liquidite import Calendrier, flux_agents, simuler


def main() -> None:
    t = Generateur(Parametres(nb_clients=5_000, attrition_mensuelle=0.04)).tout()
    o, profils = t["operations"], t["clients"].set_index("client")["profil"]
    print("Rétention par cohorte\n", retention(o).to_string())
    print("\nCourbe moyenne", courbe(retention(o)).to_dict())
    for p in ["commercante", "salarie", "artisan", "famille", "etudiant"]:
        print(f"  {p:<12}", courbe(retention(o[o["client"].map(profils) == p])).to_dict())

    fl = flux_agents(o)
    j = fl.index.get_level_values("jour")
    cal = Calendrier.apprendre(fl[(j >= date(2027, 2, 1)) & (j < date(2027, 4, 1))],
                               fetes=(date(2027, 5, 17),))
    print("\nFacteurs appris (jours 1, 5, 15, 28, 29, 30) :",
          [round(cal.par_jour_du_mois[d - 1], 2) for d in (1, 5, 15, 28, 29, 30)])
    print("\nPolitique | réglage | espèces + float à l'ouverture (F) | retraits refusés")
    for nom, reglages in [("fixe", (1.0, 1.2, 1.4, 1.6, 2.0)),
                          ("prevision", (0.5, 0.6, 0.7, 0.8, 0.9))]:
        for r in reglages:
            b = simuler(o, date(2027, 4, 1), nom, cal, reglage=r)
            print(f"  {nom:<9} {r:>4} {b.immobilise_moyen:>12,.0f} "
                  f"{100 * b.taux_retraits_refuses:6.2f} %")
    jours_paie = simuler(o, date(2027, 4, 28), "fixe", cal, reglage=1.2, fin=date(2027, 4, 30))
    jours_paie_p = simuler(o, date(2027, 4, 28), "prevision", cal, reglage=0.6,
                           fin=date(2027, 4, 30))
    print(f"\nDu 28 au 30 avril : fixe {100 * jours_paie.taux_retraits_refuses:.1f} %, "
          f"prévision {100 * jours_paie_p.taux_retraits_refuses:.1f} %")


if __name__ == "__main__":
    main()
