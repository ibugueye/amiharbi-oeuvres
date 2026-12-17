"""Le modèle financier de Mbokk, mois par mois, cellule par cellule (chapitre 22).

Toutes les valeurs par défaut sont des HYPOTHÈSES DE TRAVAIL, en francs CFA par mois
sauf mention contraire. Chacune a un commentaire qui dit d'où elle vient ou pourquoi
elle a cette valeur. Le modèle sert à comprendre ce qui compte, pas à prédire."""
from dataclasses import dataclass, field, replace
from math import exp

import pandas as pd

EUR = 655.957


@dataclass(frozen=True)
class Cellule:
    nom: str
    debut: int                    # mois d'ouverture (1 = premier mois du plan)
    actifs_max: float             # clientes actives visées à maturité
    vitesse: float                # pente de la courbe en S (par mois)
    milieu: int                   # mois où l'on atteint la moitié de actifs_max
    # Comportement mensuel moyen d'une cliente active
    envois_externes: float        # envois vers d'autres réseaux (PI-SPI, GIMACPAY…)
    montant_envoi: float
    paiements_marchands: float
    montant_paiement: float
    especes: float                # dépôts + retraits chez les agents (F)
    solde_moyen: float            # avoir moyen laissé sur le portefeuille (F)
    part_tontine: float           # part des actives membres d'un cercle
    cotisations_mois: float       # cotisations d'un membre par mois (F)
    part_credit: float            # part des actives qui empruntent dans le mois
    montant_pret: float
    part_diaspora: float          # part des actives qui envoient depuis l'étranger
    envoi_diaspora: float         # F par mois et par cliente diaspora
    part_ussd: float              # part des actives qui passent surtout par l'USSD
    code: str = ""                # court, pour nommer les colonnes par cellule
    cout_fixe: float | None = None  # coûts fixes propres ; None : cout_cellule (chapitre 26)


SENEGAL = Cellule("Sénégal", 1, 1_400_000, 0.11, 34,
                  envois_externes=1.5, montant_envoi=15_000,
                  paiements_marchands=4.0, montant_paiement=3_000,
                  especes=30_000, solde_moyen=15_000,
                  part_tontine=0.15, cotisations_mois=30_000,
                  part_credit=0.15, montant_pret=60_000,
                  part_diaspora=0.0, envoi_diaspora=0, part_ussd=0.5, code="sn")
EUROPE = Cellule("Europe (diaspora)", 10, 90_000, 0.12, 36,
                 envois_externes=0.2, montant_envoi=100 * EUR,
                 paiements_marchands=0, montant_paiement=0,
                 especes=0, solde_moyen=60 * EUR,
                 part_tontine=0.15, cotisations_mois=50 * EUR,
                 part_credit=0, montant_pret=0,
                 part_diaspora=1.0, envoi_diaspora=200 * EUR, part_ussd=0, code="eu")
CEMAC = Cellule("CEMAC (Cameroun)", 25, 450_000, 0.13, 52,
                envois_externes=1.2, montant_envoi=15_000,
                paiements_marchands=2.0, montant_paiement=3_000,
                especes=25_000, solde_moyen=12_000,
                part_tontine=0.12, cotisations_mois=30_000,
                part_credit=0.08, montant_pret=50_000,
                part_diaspora=0.0, envoi_diaspora=0, part_ussd=0.5, code="cm")
# Chapitre 26 : la Côte d'Ivoire, un pays de plus dans la cellule UEMOA. Pas de base ni
# d'infrastructure propres : une équipe locale, un bureau, la conformité nationale.
COTE_DIVOIRE = Cellule("Côte d'Ivoire", 30, 800_000, 0.12, 52,
                       envois_externes=1.5, montant_envoi=15_000,
                       paiements_marchands=3.0, montant_paiement=3_000,
                       especes=30_000, solde_moyen=15_000,
                       part_tontine=0.12, cotisations_mois=30_000,
                       part_credit=0.10, montant_pret=60_000,
                       part_diaspora=0.0, envoi_diaspora=0, part_ussd=0.4, code="ci",
                       cout_fixe=8_000_000)


@dataclass(frozen=True)
class Hypotheses:
    mois: int = 60
    cellules: tuple[Cellule, ...] = (SENEGAL, EUROPE, CEMAC)
    # -- Prix (chapitres 1, 10, 11, 13) --------------------------------------------------
    frais_externe_effectif: float = 0.003   # 0,5 % au-delà de 8 000 F/jour gratuits (ch. 11)
    commission_marchande: float = 0.008     # payée par le commerçant
    commission_tontine: float = 0.005       # sur les cotisations encaissées (ch. 1)
    frais_diaspora: float = 0.01            # 1 % affiché, pas de marge de change (ch. 1)
    rendement_flottant: float = 0.03        # par an, placements autorisés (ch. 2)
    marge_credit_mensuelle: float = 0.02    # plafond de l'usure à 24 %/an (ch. 16)
    part_credit_mbokk: float = 0.35         # part de la marge versée à Mbokk par l'IMF
    # -- Partenaires (chapitre 2) -------------------------------------------------------------
    mois_agrement_eme: int = 18             # avant : distributeur d'un émetteur partenaire
    part_emetteur: float = 0.30             # part des revenus de transaction cédée avant
    part_flottant_emetteur: float = 0.80    # avant l'agrément, le flottant est chez lui
    # -- Coûts variables --------------------------------------------------------------------
    commission_agents: float = 0.002        # sur les espèces : dépôts et retraits gratuits
    cout_ussd_session: float = 8.0          # par session (agrégateur)
    sessions_ussd: float = 8.0              # par mois et par cliente USSD
    sms_par_active: float = 1.0             # notifications dans l'application sinon
    cout_sms: float = 12.0
    cout_rail_externe: float = 0.001        # frais facturés par le rail ou le partenaire
    cout_kyc: float = 300.0                 # par nouvelle cliente (vérification niveau 2)
    cac: float = 1_500.0                    # acquisition par cliente nouvelle (parrainage…)
    attrition: float = 0.03                 # part des actives perdues chaque mois
    # -- Coûts fixes ----------------------------------------------------------------------------
    effectif_initial: int = 15
    effectif_final: int = 70
    cout_salarie: float = 1_500_000         # chargé, moyenne Dakar et Paris confondus
    infra_base: float = 3_000_000
    infra_par_mille_actives: float = 1_200.0
    frais_generaux: float = 6_000_000       # loyers, audit, juridique, assurances
    marketing_marque: float = 8_000_000
    cout_cellule: float = 15_000_000        # coûts fixes propres d'une cellule ouverte
    # -- Financement ------------------------------------------------------------------------
    capital_reglementaire: float = 300_000_000   # HYPOTHÈSE : à fixer selon les textes
    tresorerie_initiale: float = 500_000_000


def cout_propre(c: Cellule, h: "Hypotheses") -> float:
    return h.cout_cellule if c.cout_fixe is None else c.cout_fixe


def avec_cellule(h: "Hypotheses", c: Cellule) -> "Hypotheses":
    """Les mêmes hypothèses, avec une cellule (ou un pays) de plus (chapitre 26)."""
    return replace(h, cellules=(*h.cellules, c))


def actifs_cible(c: Cellule, m: int) -> float:
    """Courbe en S (logistique) : lente au début, rapide au milieu, plafonnée ensuite."""
    if m < c.debut:
        return 0.0
    return c.actifs_max / (1 + exp(-c.vitesse * (m - c.milieu)))


def projeter(h: Hypotheses | None = None) -> pd.DataFrame:
    h = h or Hypotheses()
    lignes = []
    tresorerie = h.tresorerie_initiale
    precedents = {c.nom: 0.0 for c in h.cellules}
    for m in range(1, h.mois + 1):
        r: dict[str, float] = {"mois": m}
        actifs_tot = nouvelles_tot = 0.0
        rev = {k: 0.0 for k in ["externes", "marchands", "tontine", "diaspora", "flottant",
                                "credit"]}
        var = {k: 0.0 for k in ["agents", "ussd_sms", "rails", "kyc", "acquisition"]}
        cellules_ouvertes, cout_cellules = 0, 0.0
        par_cellule: dict[str, float] = {}
        avant_agrement = m < h.mois_agrement_eme
        for c in h.cellules:
            a = actifs_cible(c, m)
            if a == 0:
                continue
            cellules_ouvertes += 1
            cout_cellules += cout_propre(c, h)
            avant_rev, avant_var = sum(rev.values()), sum(var.values())
            # Pour avoir a actives, il faut remplacer celles qui partent, et ajouter le reste.
            nouvelles = max(0.0, a - precedents[c.nom] * (1 - h.attrition))
            precedents[c.nom] = a
            actifs_tot += a
            nouvelles_tot += nouvelles
            volume_ext = a * c.envois_externes * c.montant_envoi
            rev["externes"] += volume_ext * h.frais_externe_effectif
            rev["marchands"] += a * c.paiements_marchands * c.montant_paiement \
                * h.commission_marchande
            rev["tontine"] += a * c.part_tontine * c.cotisations_mois * h.commission_tontine
            rev["diaspora"] += a * c.part_diaspora * c.envoi_diaspora * h.frais_diaspora
            part_flottant = 1 - h.part_flottant_emetteur if avant_agrement else 1.0
            rev["flottant"] += a * c.solde_moyen * h.rendement_flottant / 12 * part_flottant
            rev["credit"] += a * c.part_credit * c.montant_pret * h.marge_credit_mensuelle \
                * h.part_credit_mbokk
            var["agents"] += a * c.especes * h.commission_agents
            var["ussd_sms"] += a * (c.part_ussd * h.sessions_ussd * h.cout_ussd_session
                                    + h.sms_par_active * h.cout_sms)
            var["rails"] += (volume_ext + a * c.part_diaspora * c.envoi_diaspora) \
                * h.cout_rail_externe
            var["kyc"] += nouvelles * h.cout_kyc
            var["acquisition"] += nouvelles * h.cac
            par_cellule[f"cellule_{c.code}_revenus"] = sum(rev.values()) - avant_rev
            par_cellule[f"cellule_{c.code}_variables"] = sum(var.values()) - avant_var
        transactions = rev["externes"] + rev["marchands"] + rev["tontine"] + rev["diaspora"]
        cession = transactions * h.part_emetteur if avant_agrement else 0.0
        effectif = h.effectif_initial + (h.effectif_final - h.effectif_initial) * (m - 1) \
            / max(1, h.mois - 1)
        fixes = {"personnel": effectif * h.cout_salarie,
                 "infrastructure": h.infra_base + actifs_tot / 1_000 * h.infra_par_mille_actives,
                 "frais_generaux": h.frais_generaux,
                 "marque": h.marketing_marque,
                 "cellules": cout_cellules}
        revenus = sum(rev.values()) - cession
        couts = sum(var.values()) + sum(fixes.values())
        resultat = revenus - couts
        immobilise = h.capital_reglementaire if m == h.mois_agrement_eme else 0.0
        tresorerie += resultat - immobilise
        r.update({"actives": actifs_tot, "nouvelles": nouvelles_tot,
                  **{f"rev_{k}": v for k, v in rev.items()}, "cession_emetteur": -cession,
                  "revenus": revenus, **{f"var_{k}": v for k, v in var.items()},
                  **{f"fixe_{k}": v for k, v in fixes.items()},
                  "couts": couts, "resultat": resultat, "capital_immobilise": immobilise,
                  "tresorerie": tresorerie, "effectif": effectif, **par_cellule})
        lignes.append(r)
    return pd.DataFrame(lignes).set_index("mois")


@dataclass(frozen=True)
class Synthese:
    actives_fin: float
    revenus_annee: list[float]
    resultat_annee: list[float]
    mois_equilibre: int | None            # premier mois au résultat positif, durablement
    tresorerie_min: float
    besoin_financement: float             # ce qu'il faut lever en plus de la trésorerie initiale
    revenu_par_active: float              # dernier mois
    contribution_par_active: float        # revenu moins coûts variables hors acquisition
    retour_cac_mois: float | None
    valeurs: dict[str, float] = field(default_factory=dict)


def synthese(p: pd.DataFrame, h: Hypotheses | None = None) -> Synthese:
    h = h or Hypotheses()
    annees = [p.loc[(p.index > 12 * i) & (p.index <= 12 * (i + 1))] for i in range(h.mois // 12)]
    positifs = p["resultat"] > 0
    equilibre = None
    for m in p.index:
        if positifs.loc[m:].all():
            equilibre = int(m)
            break
    fin = p.iloc[-1]
    variables = sum(fin[f"var_{k}"] for k in ["agents", "ussd_sms", "rails", "kyc"])
    contrib = (fin["revenus"] - variables) / fin["actives"]
    retour = h.cac / contrib if contrib > 0 else None
    tmin = float(p["tresorerie"].min())
    return Synthese(float(fin["actives"]), [float(a["revenus"].sum()) for a in annees],
                    [float(a["resultat"].sum()) for a in annees], equilibre, tmin,
                    max(0.0, -tmin), float(fin["revenus"] / fin["actives"]), float(contrib),
                    retour)


def scenarios(h: Hypotheses | None = None) -> dict[str, Hypotheses]:
    """Prudent : adoption et usage plus faibles, coûts plus élevés. Ambitieux : l'inverse."""
    h = h or Hypotheses()

    def ajuster(f_actifs: float, f_usage: float, f_cout: float) -> Hypotheses:
        cells = tuple(replace(c, actifs_max=c.actifs_max * f_actifs,
                              paiements_marchands=c.paiements_marchands * f_usage,
                              part_credit=c.part_credit * f_usage) for c in h.cellules)
        return replace(h, cellules=cells, cac=h.cac * f_cout,
                       commission_agents=h.commission_agents * f_cout)
    return {"prudent": ajuster(0.6, 0.7, 1.3), "central": h, "ambitieux": ajuster(1.3, 1.2, 0.85)}


def sensibilite(h: Hypotheses, ecart: float = 0.2) -> pd.DataFrame:
    """Effet d'une variation de ±ecart de chaque hypothèse sur le résultat de l'année 5."""
    base = synthese(projeter(h), h).resultat_annee[-1]
    noms = ["frais_externe_effectif", "commission_marchande", "commission_tontine",
            "frais_diaspora", "rendement_flottant", "part_credit_mbokk", "commission_agents",
            "cac", "attrition", "cout_salarie", "cout_ussd_session"]
    lignes = []
    for n in noms:
        v = getattr(h, n)
        bas = synthese(projeter(replace(h, **{n: v * (1 - ecart)})), h).resultat_annee[-1]
        haut = synthese(projeter(replace(h, **{n: v * (1 + ecart)})), h).resultat_annee[-1]
        lignes.append({"hypothese": n, "moins": bas - base, "plus": haut - base,
                       "amplitude": abs(haut - bas)})
    return pd.DataFrame(lignes).sort_values("amplitude", ascending=False).reset_index(drop=True)


# -- États annuels, résultat par cellule, Monte-Carlo (chapitre 22) ---------------------------
def etats_annuels(p: pd.DataFrame) -> pd.DataFrame:
    """Compte de résultat simplifié et flux de trésorerie, année par année."""
    annee = (p.index - 1) // 12 + 1
    g = p.groupby(annee)
    out = pd.DataFrame({
        "revenus": g["revenus"].sum(),
        "couts_variables": g[[c for c in p.columns if c.startswith("var_")]].sum().sum(axis=1),
        "couts_fixes": g[[c for c in p.columns if c.startswith("fixe_")]].sum().sum(axis=1),
        "resultat": g["resultat"].sum(),
        "capital_immobilise": g["capital_immobilise"].sum(),
        "tresorerie_fin": g["tresorerie"].last(),
        "actives_fin": g["actives"].last(),
    })
    out["marge_contribution"] = (out["revenus"] - out["couts_variables"]) / out["revenus"]
    out.index.name = "annee"
    return out


def resultat_par_cellule(p: pd.DataFrame, h: Hypotheses | None = None,
                         mois: slice = slice(49, 60)) -> pd.DataFrame:
    """Contribution de chaque cellule, moins son coût propre, moins une part des coûts
    communs (personnel, infrastructure, frais généraux, marque) au prorata des revenus.
    La clé de répartition est un choix : elle se discute, et se dit."""
    h = h or Hypotheses()
    q = p.loc[mois]
    communs = q[["fixe_personnel", "fixe_infrastructure", "fixe_frais_generaux",
                 "fixe_marque"]].sum().sum()
    lignes = []
    revenus_total = sum(q[f"cellule_{c.code}_revenus"].sum() for c in h.cellules
                        if f"cellule_{c.code}_revenus" in q)
    for c in h.cellules:
        col = f"cellule_{c.code}_revenus"
        if col not in q:
            continue
        rev = q[col].fillna(0).sum()
        var = q[f"cellule_{c.code}_variables"].fillna(0).sum()
        propre = cout_propre(c, h) * int(q[col].notna().sum())
        part = communs * rev / revenus_total if revenus_total else 0.0
        lignes.append({"cellule": c.nom, "revenus": rev, "contribution": rev - var,
                       "cout_propre": propre, "part_communs": part,
                       "resultat": rev - var - propre - part})
    return pd.DataFrame(lignes).set_index("cellule")


def economie_au_plateau(code: str, h: Hypotheses | None = None) -> dict[str, float]:
    """Économie mensuelle d'une cellule une fois son adoption plafonnée (chapitre 24).

    Au plateau, la cellule ne recrute plus que pour remplacer les clientes qui partent.
    On lit au mois final de la projection le revenu et le coût de service par cliente,
    qui ne dépendent plus du nombre de clientes une fois l'agrément obtenu."""
    h = h or Hypotheses()
    c = next((x for x in h.cellules if x.code == code), None)
    if c is None:
        raise ValueError(f"cellule inconnue : {code}")
    p = projeter(h)
    m = h.mois
    a, a0 = actifs_cible(c, m), actifs_cible(c, m - 1)
    if a == 0:
        raise ValueError(f"cellule {code} fermée au mois {m}")
    nouvelles = max(0.0, a - a0 * (1 - h.attrition))
    cout_arrivee = h.cac + h.cout_kyc
    revenu = float(p.loc[m, f"cellule_{code}_revenus"]) / a
    service = (float(p.loc[m, f"cellule_{code}_variables"]) - nouvelles * cout_arrivee) / a
    remplacement = c.actifs_max * h.attrition * cout_arrivee
    marge = c.actifs_max * (revenu - service)
    return {"actives": c.actifs_max, "revenu_par_active": revenu,
            "service_par_active": service, "marge_de_service": marge,
            "remplacement": remplacement, "cout_propre": cout_propre(c, h),
            "resultat_mensuel": marge - remplacement - cout_propre(c, h)}


def monte_carlo(h: Hypotheses | None = None, tirages: int = 500,
                graine: int = 2027) -> pd.DataFrame:
    """Fait varier ensemble les hypothèses les plus sensibles, selon des lois simples,
    et renvoie, pour chaque tirage, le besoin de financement et le mois d'équilibre.
    Les variations de l'adoption et de l'usage sont corrélées : un marché qui adopte
    vite utilise aussi davantage."""
    import numpy as np
    h = h or Hypotheses()
    r = np.random.default_rng(graine)
    lignes = []
    for _ in range(tirages):
        commun = r.normal()
        f_adoption = float(np.exp(0.25 * (0.7 * commun + 0.71 * r.normal())))
        f_usage = float(np.exp(0.20 * (0.7 * commun + 0.71 * r.normal())))
        cells = tuple(replace(c, actifs_max=c.actifs_max * f_adoption,
                              paiements_marchands=c.paiements_marchands * f_usage,
                              part_credit=c.part_credit * f_usage) for c in h.cellules)
        hh = replace(h, cellules=cells,
                     commission_marchande=h.commission_marchande * float(r.uniform(0.7, 1.3)),
                     cac=h.cac * float(r.lognormal(0, 0.25)),
                     commission_agents=h.commission_agents * float(r.uniform(0.8, 1.2)),
                     attrition=float(r.uniform(0.02, 0.04)),
                     frais_diaspora=h.frais_diaspora * float(r.uniform(0.8, 1.2)))
        s = synthese(projeter(hh), hh)
        lignes.append({"besoin": s.besoin_financement, "equilibre": s.mois_equilibre,
                       "resultat_an5": s.resultat_annee[-1]})
    return pd.DataFrame(lignes)
