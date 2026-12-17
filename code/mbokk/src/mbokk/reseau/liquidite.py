"""Combien d'espèces et de monnaie électronique chaque agent doit-il avoir le matin ?

Un agent qui manque d'espèces refuse un retrait ; un agent qui manque de monnaie
électronique refuse un dépôt. Dans les deux cas, la cliente repart mécontente, et le
pilote du chapitre 3 en a fait un critère d'échec : plus de 5 % de retraits refusés.
Ce module prévoit les besoins de chaque agent pour le lendemain, à partir de son
historique et du calendrier, et mesure par simulation ce que vaut la prévision."""
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Calendrier:
    """Ce que l'on sait des jours à venir. Les facteurs par jour du mois s'apprennent sur
    l'historique ; celui des fêtes vient, la première année, de l'expérience des partenaires."""
    fetes: tuple[date, ...] = ()
    facteur_veille_fete: float = 2.0                 # sur les dix jours avant une fête
    par_jour_du_mois: tuple[float, ...] = (1.0,) * 31

    def facteur(self, jour: date) -> float:
        f = self.par_jour_du_mois[jour.day - 1]
        if any(0 <= (fete - jour).days <= 10 for fete in self.fetes):
            f *= self.facteur_veille_fete
        return f

    @classmethod
    def apprendre(cls, flux: pd.DataFrame, fetes: tuple[date, ...] = (),
                  facteur_veille_fete: float = 2.0) -> "Calendrier":
        """Rapport, pour chaque jour du mois, des retraits moyens à la moyenne générale.
        Les veilles de fête sont exclues du calcul pour ne pas les compter deux fois."""
        jours = pd.Series(flux.index.get_level_values("jour"), index=flux.index)
        hors_fete = ~jours.map(lambda j: any(0 <= (f - j).days <= 10 for f in fetes))
        f = flux[hors_fete.to_numpy()]
        jm = pd.to_datetime(f.index.get_level_values("jour")).day
        moyenne = f["sorties"].mean()
        par_jour = f["sorties"].groupby(jm).mean() / moyenne
        return cls(fetes, facteur_veille_fete,
                   tuple(float(par_jour.get(d, 1.0)) for d in range(1, 32)))


def flux_agents(operations: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par agent et par jour : espèces reçues (dépôts) et rendues (retraits)."""
    o = operations[operations["agent"].astype(str) != ""]
    o = o.assign(jour=pd.to_datetime(o["jour"]).dt.date)
    t = o.pivot_table(index=["agent", "jour"], columns="type", values="montant",
                      aggfunc="sum", fill_value=0)
    jours = pd.date_range(min(o["jour"]), max(o["jour"])).date
    grille = pd.MultiIndex.from_product([sorted(o["agent"].unique()), jours],
                                        names=["agent", "jour"])
    t = t.reindex(grille, fill_value=0)
    return pd.DataFrame({"entrees": t.get("depot", 0), "sorties": t.get("retrait", 0)})


@dataclass(frozen=True)
class Cibles:
    especes: float          # à avoir en caisse à l'ouverture
    float_: float           # monnaie électronique à avoir à l'ouverture


def cibles_fixes(historique: pd.DataFrame, marge: float = 1.0) -> Cibles:
    """La règle simple : la moyenne des derniers jours, avec une marge."""
    return Cibles(float(historique["sorties"].mean() * marge),
                  float(historique["entrees"].mean() * marge))


def cibles_prevues(historique: pd.DataFrame, jour: date, cal: Calendrier,
                   niveau: float = 0.9, fenetre: int = 28) -> Cibles:
    """Le 90e centile des derniers jours, ramené à un jour ordinaire, multiplié par le
    facteur du jour visé. On couvre ainsi neuf jours sur dix, y compris les jours forts."""
    h = historique.tail(fenetre)
    facteurs = np.array([cal.facteur(j) for j in h.index])
    sorties = np.quantile(h["sorties"].to_numpy() / facteurs, niveau)
    entrees = np.quantile(h["entrees"].to_numpy() / facteurs, niveau)
    f = cal.facteur(jour)
    return Cibles(float(sorties * f), float(entrees * f))


@dataclass(frozen=True)
class Bilan:
    retraits: int
    retraits_refuses: int
    depots: int
    depots_refuses: int
    immobilise_moyen: float          # espèces + monnaie électronique à l'ouverture

    @property
    def taux_retraits_refuses(self) -> float:
        return self.retraits_refuses / self.retraits if self.retraits else 0.0


def simuler(operations: pd.DataFrame, debut: date, politique: str, cal: Calendrier,
            apprentissage: int = 28, reglage: float | None = None,
            fin: date | None = None) -> Bilan:
    """Rejoue la journée de chaque agent, opération par opération, dans l'ordre des heures.
    Chaque matin, l'agent est réapprovisionné à ses cibles (achat ou vente de float)."""
    flux = flux_agents(operations)
    o = operations[operations["agent"].astype(str) != ""]
    o = o.assign(jour=pd.to_datetime(o["jour"]).dt.date).sort_values(["jour", "heure"])
    par_jour = dict(tuple(o.groupby(["agent", "jour"])))
    retraits = refus_r = depots = refus_d = 0
    immobilise = []
    for agent, hist in flux.groupby(level="agent"):
        hist = hist.droplevel("agent")
        for jour in hist.index:
            if jour < debut or (fin is not None and jour > fin):
                continue
            passe = hist.loc[:jour - timedelta(days=1)].tail(apprentissage)
            if len(passe) < 7:
                continue
            if politique == "fixe":
                c = cibles_fixes(passe, reglage or 1.0)
            else:
                c = cibles_prevues(passe, jour, cal, niveau=reglage or 0.9)
            especes, flot = c.especes, c.float_
            immobilise.append(especes + flot)
            ops = par_jour.get((agent, jour))
            if ops is None:
                continue
            for type_, m in zip(ops["type"], ops["montant"], strict=True):
                if type_ == "retrait":
                    retraits += 1
                    if m <= especes:
                        especes, flot = especes - m, flot + m
                    else:
                        refus_r += 1
                else:
                    depots += 1
                    if m <= flot:
                        especes, flot = especes + m, flot - m
                    else:
                        refus_d += 1
    return Bilan(retraits, refus_r, depots, refus_d,
                 float(np.mean(immobilise)) if immobilise else 0.0)
