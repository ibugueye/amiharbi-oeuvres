"""Chapitre 25 : l'avance sur encaissements, simulée sur quatre profils de commerçants.

    python exemples/ch25_avances.py

Pour chaque profil, 1 000 commerçants fictifs : 90 jours d'encaissements servent à calculer
l'offre, puis les 120 jours suivants à la rembourser au rythme de leurs ventes."""
import random
from statistics import median

from mbokk.avances.api import Historique, calculer_offre, jours_pour_rembourser


def journaliers(profil: str, r: random.Random) -> list[int]:
    base = r.lognormvariate(9.6, 0.5)                    # médiane environ 15 000 F par jour
    jours = []
    for j in range(210):
        x = base * r.lognormvariate(0, 0.35)
        if j % 7 == 6:
            x *= 0.3                                       # le dimanche, peu de ventes
        if profil == "saisonnier" and j % 30 >= 26:
            x *= 2.2                                       # fins de mois fortes
        if profil == "saisonnier" and j % 30 < 10:
            x *= 0.6
        if profil == "baisse lente" and j >= 90:
            x *= 0.996 ** (j - 90)                         # perd 0,4 % par jour après l'offre
        if profil == "effondrement" and j >= 90:
            x *= 0.985 ** (j - 90)                         # perd 1,5 % par jour après l'offre
        if profil == "choc" and 100 <= j < 121:
            x = 0                                          # trois semaines fermé (maladie, travaux)
        if r.random() < 0.05:
            x = 0                                          # jours sans vente
        jours.append(int(x) // 100 * 100)
    return jours


def main() -> None:
    print("Profil | avance médiane | taux médian | jours médians | soldées en 120 j "
          "| intérêts payés (part du montant) | reste à 120 j (part du montant, si non soldée)")
    for profil in ("régulier", "saisonnier", "choc", "baisse lente", "effondrement"):
        r = random.Random(25)
        offres, jours, soldees, restes, couts, montants, taux = 0, [], 0, [], [], [], []
        for _ in range(1_000):
            j = journaliers(profil, r)
            h = Historique(sum(j[:90]), sum(j[60:90]), sum(1 for x in j[:90] if x), 200)
            o = calculer_offre(h)
            if not o.possible:
                continue
            offres += 1
            montants.append(o.montant)
            taux.append(o.taux)
            n, payes, reste = jours_pour_rembourser(o.montant, o.taux, j[90:210])
            couts.append(payes / o.montant)
            if n is not None:
                soldees += 1
                jours.append(n)
            else:
                restes.append(reste / o.montant)
        print(f"{profil:<12} {median(montants):>10,.0f} {median(taux):>7} "
              f"{median(jours) if jours else '-':>6} {soldees / offres:>8.1%} "
              f"{median(couts):>8.2%} {(median(restes) if restes else 0):>8.1%}")


if __name__ == "__main__":
    main()
