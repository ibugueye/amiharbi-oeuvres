"""Chapitre 22 : projeter le business plan de Mbokk et l'exporter.

    python exemples/ch22_plan.py      (quelques secondes)

Écrit plan/projection_centrale.csv et affiche les tableaux du chapitre."""
from dataclasses import replace
from pathlib import Path

from mbokk.plan.modele import Hypotheses, projeter, scenarios, sensibilite, synthese

M = 1e6


def main() -> None:
    h = Hypotheses()
    p = projeter(h)
    s = synthese(p, h)
    Path("plan").mkdir(exist_ok=True)
    p.round(0).to_csv("plan/projection_centrale.csv")
    print("Fin de chaque année (scénario central)")
    for m in (12, 24, 36, 48, 60):
        r = p.loc[m]
        print(f"  mois {m:>2} : {r.actives:>10,.0f} actives | revenus {r.revenus / M:6.1f} M | "
              f"coûts {r.couts / M:6.1f} M | résultat {r.resultat / M:7.1f} M | "
              f"trésorerie {r.tresorerie / M:8.0f} M")
    print("\nRevenus par année (milliards F)", [round(x / 1e9, 2) for x in s.revenus_annee])
    print("Résultat par année (milliards F)", [round(x / 1e9, 2) for x in s.resultat_annee])
    print("Équilibre au mois", s.mois_equilibre, "| besoin de financement",
          round(s.besoin_financement / 1e9, 2), "Md F")
    print(f"Revenu par active {s.revenu_par_active:.0f} F | contribution "
          f"{s.contribution_par_active:.0f} F | retour du CAC {s.retour_cac_mois:.1f} mois")
    annee5 = p.loc[49:60]
    postes = annee5.filter(regex="^(rev_|var_|fixe_)").sum() / M
    print("\nAnnée 5, millions de F\n", postes.round(0))
    cession = -p["cession_emetteur"].sum()
    flottant_perdu = projeter(replace(h, part_flottant_emetteur=0.0))["rev_flottant"].sum() \
        - p["rev_flottant"].sum()
    print(f"\nCoût du partenaire émetteur avant l'agrément : cession {cession / M:.0f} M, "
          f"flottant laissé {flottant_perdu / M:.0f} M")
    tard = synthese(projeter(replace(h, mois_agrement_eme=30)), h)
    print("Agrément au mois 30 au lieu de 18 : besoin", round(tard.besoin_financement / 1e9, 2),
          "Md F, équilibre au mois", tard.mois_equilibre)
    print("\nScénarios")
    for nom, hh in scenarios(h).items():
        ss = synthese(projeter(hh), hh)
        print(f"  {nom:<9} actives {ss.actives_fin:>10,.0f} | résultat an 5 "
              f"{ss.resultat_annee[-1] / 1e9:5.2f} Md | équilibre {ss.mois_equilibre} | "
              f"besoin {ss.besoin_financement / 1e9:.2f} Md")
    t = sensibilite(h)
    print("\nSensibilité du résultat de l'année 5 à ±20 % (millions F)")
    print(t.assign(moins=(t.moins / M).round(0), plus=(t.plus / M).round(0))
          [["hypothese", "moins", "plus"]].to_string(index=False))


if __name__ == "__main__":
    main()
