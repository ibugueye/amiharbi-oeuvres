"""
Moteur de calcul des états financiers prévisionnels.
Prend le dict `projet` (voir data_model.py) et retourne un dict de résultats
(DataFrames + séries) prêts à être affichés / exportés.
"""
import numpy as np
import pandas as pd

MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
        "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]


def _annee_cols(n):
    return [f"Année {i}" for i in range(1, n + 1)]


def compute_all(projet):
    info = projet["info"]
    n = int(info["duree_annees"])
    annees = list(range(1, n + 1))
    calendar_years = [int(info["annee_1"]) + i for i in range(n)]
    cols = _annee_cols(n)
    tva_rate = (info.get("taux_tva", 0) or 0) / 100.0 if info.get("assujetti_tva") else 0.0

    res = {"annees": annees, "calendar_years": calendar_years, "cols": cols}

    # ---------- 1. CHIFFRE D'AFFAIRES ----------
    ca_df = projet["ca_annuel"].copy()
    for c in cols:
        if c not in ca_df.columns:
            ca_df[c] = 0.0
    ca_df = ca_df[["Produit / Service"] + cols].fillna(0.0)
    ca_total = ca_df[cols].sum(numeric_only=True)
    res["ca_par_produit"] = ca_df
    res["ca_total"] = ca_total

    # marges par produit (issues du référentiel produits)
    prod_ref = projet["produits"].copy()
    prod_ref["Marge unitaire"] = prod_ref["Prix de vente unitaire HT"] - prod_ref["Coût d'achat / revient unitaire HT"]
    prod_ref["Taux de marge"] = np.where(
        prod_ref["Prix de vente unitaire HT"] != 0,
        prod_ref["Marge unitaire"] / prod_ref["Prix de vente unitaire HT"],
        0.0,
    )
    prod_ref["Taux de coût"] = 1 - prod_ref["Taux de marge"]

    # achats directs = CA * taux de cout, par produit puis total
    achats_df = ca_df[["Produit / Service"]].copy()
    for c in cols:
        taux_cout = ca_df["Produit / Service"].map(
            prod_ref.set_index("Produit / Service")["Taux de coût"]
        ).fillna(0.6)
        achats_df[c] = ca_df[c] * taux_cout
    achats_total = achats_df[cols].sum(numeric_only=True)
    res["achats_par_produit"] = achats_df
    res["achats_total"] = achats_total

    marge_commerciale = ca_total - achats_total
    res["marge_commerciale"] = marge_commerciale
    res["taux_marge"] = np.where(ca_total != 0, marge_commerciale / ca_total, 0.0)

    # ---------- 2. INVESTISSEMENTS & AMORTISSEMENTS ----------
    inv = projet["investissements"].copy()
    if inv.empty:
        inv = pd.DataFrame(columns=["Désignation", "Catégorie", "Montant HT",
                                     "Année d'acquisition", "Durée d'amortissement (années)"])
    dotations = pd.Series(0.0, index=cols)
    vnc = pd.DataFrame(0.0, index=inv.index, columns=cols)
    invest_par_annee = pd.Series(0.0, index=cols)
    invest_par_categorie = pd.DataFrame(0.0, index=["Corporel", "Incorporel", "Financier"], columns=cols)

    for idx, row in inv.iterrows():
        montant = float(row.get("Montant HT", 0) or 0)
        annee_acq = int(row.get("Année d'acquisition", 1) or 1)
        duree = max(float(row.get("Durée d'amortissement (années)", 1) or 1), 1)
        cat = row.get("Catégorie", "Corporel")
        if 1 <= annee_acq <= n:
            invest_par_annee[f"Année {annee_acq}"] += montant
            if cat in invest_par_categorie.index:
                invest_par_categorie.loc[cat, f"Année {annee_acq}"] += montant
        dotation_annuelle = montant / duree if cat != "Financier" else 0.0
        cumul = 0.0
        for y in annees:
            col = f"Année {y}"
            if y >= annee_acq and (y - annee_acq) < duree and cat != "Financier":
                dotations[col] += dotation_annuelle
                cumul += dotation_annuelle
            vnc.loc[idx, col] = max(montant - cumul, 0.0) if y >= annee_acq else 0.0

    res["investissements_detail"] = inv
    res["invest_par_annee"] = invest_par_annee
    res["invest_par_categorie"] = invest_par_categorie
    res["dotations_amortissements"] = dotations
    res["vnc_totale"] = vnc.sum(axis=0) if not vnc.empty else pd.Series(0.0, index=cols)

    # ---------- 3. FINANCEMENT ----------
    def _somme_par_annee(df, montant_col="Montant"):
        s = pd.Series(0.0, index=cols)
        if df is None or df.empty:
            return s
        for _, r in df.iterrows():
            a = int(r.get("Année", 1) or 1)
            if 1 <= a <= n:
                s[f"Année {a}"] += float(r.get(montant_col, 0) or 0)
        return s

    capital_annee = _somme_par_annee(projet["capital"])
    cc_annee = _somme_par_annee(projet["comptes_courants"])
    subventions_annee = _somme_par_annee(projet["subventions"])
    dividendes_annee = _somme_par_annee(projet["dividendes"])

    # Emprunts : amortissement linéaire du capital + intérêts sur capital restant dû
    emprunts = projet["emprunts"].copy()
    emprunt_nouveau = pd.Series(0.0, index=cols)
    remboursement_capital = pd.Series(0.0, index=cols)
    interets = pd.Series(0.0, index=cols)
    capital_restant_du = pd.Series(0.0, index=cols)

    for _, r in emprunts.iterrows():
        montant = float(r.get("Montant", 0) or 0)
        if montant <= 0:
            continue
        taux = float(r.get("Taux annuel (%)", 0) or 0) / 100.0
        duree = max(int(r.get("Durée (années)", 1) or 1), 1)
        depart = int(r.get("Année de départ", 1) or 1)
        if 1 <= depart <= n:
            emprunt_nouveau[f"Année {depart}"] += montant
        amort_annuel = montant / duree
        solde = montant
        for y in annees:
            col = f"Année {y}"
            if y < depart:
                continue
            annee_dans_emprunt = y - depart
            if annee_dans_emprunt < duree:
                interets[col] += solde * taux
                remboursement_capital[col] += amort_annuel
                solde -= amort_annuel
                solde = max(solde, 0)
            capital_restant_du[col] += max(solde, 0)

    res["capital_annee"] = capital_annee
    res["cc_annee"] = cc_annee
    res["subventions_annee"] = subventions_annee
    res["dividendes_annee"] = dividendes_annee
    res["emprunt_nouveau"] = emprunt_nouveau
    res["remboursement_capital_emprunt"] = remboursement_capital
    res["interets_emprunt"] = interets
    res["capital_restant_du"] = capital_restant_du

    # ---------- 4. CHARGES DE PERSONNEL ----------
    pers = projet["personnel"].copy()
    charges_personnel = pd.Series(0.0, index=cols)
    for _, r in pers.iterrows():
        salaire = float(r.get("Salaire brut mensuel", 0) or 0)
        taux_charges = float(r.get("Charges sociales (%)", 0) or 0) / 100.0
        mois_an1 = float(r.get("Mois travaillés Année 1", 12) or 0)
        annee_entree = int(r.get("Année d'entrée", 1) or 1)
        for y in annees:
            col = f"Année {y}"
            if y < annee_entree:
                continue
            mois = mois_an1 if y == annee_entree else 12
            charges_personnel[col] += salaire * (1 + taux_charges) * mois
    res["charges_personnel"] = charges_personnel

    # ---------- 5. CHARGES FIXES (charges externes) ----------
    cf = projet["charges_fixes"].copy()
    charges_fixes = pd.Series(0.0, index=cols)
    cf_detail = pd.DataFrame(index=cf["Poste"] if not cf.empty else [], columns=cols, dtype=float)
    for idx, r in cf.iterrows():
        base = float(r.get("Montant annuel HT (Année 1)", 0) or 0)
        evol = float(r.get("Évolution annuelle (%)", 0) or 0) / 100.0
        for y in annees:
            col = f"Année {y}"
            val = base * ((1 + evol) ** (y - 1))
            charges_fixes[col] += val
            if not cf.empty:
                cf_detail.loc[r["Poste"], col] = val
    res["charges_fixes"] = charges_fixes
    res["charges_fixes_detail"] = cf_detail

    # ---------- 6. AUTRES IMPOTS & TAXES ----------
    at = projet["autres_taxes"].copy()
    autres_taxes = pd.Series(0.0, index=cols)
    for _, r in at.iterrows():
        montant = float(r.get("Montant annuel", 0) or 0)
        for c in cols:
            autres_taxes[c] += montant
    res["autres_taxes"] = autres_taxes

    # ---------- 7. COMPTE DE RESULTAT ----------
    total_produits = ca_total.copy()
    total_produits.name = "Total produits"
    ebe = marge_commerciale - charges_fixes - charges_personnel - autres_taxes
    resultat_exploitation = ebe - dotations
    resultat_avant_impot = resultat_exploitation - interets

    taux_is = info.get("taux_is", [15.0] * n)
    if len(taux_is) < n:
        taux_is = list(taux_is) + [taux_is[-1] if taux_is else 15.0] * (n - len(taux_is))

    is_du = pd.Series(0.0, index=cols)
    deficit_reportable = 0.0
    if info.get("soumis_is", True):
        for i, y in enumerate(annees):
            col = f"Année {y}"
            resultat_avant_deficit = resultat_avant_impot[col]
            base_imposable = resultat_avant_deficit - deficit_reportable
            if base_imposable <= 0:
                is_du[col] = 0.0
                deficit_reportable = deficit_reportable - resultat_avant_deficit
            else:
                is_du[col] = base_imposable * (taux_is[i] / 100.0)
                deficit_reportable = 0.0
    resultat_net = resultat_avant_impot - is_du
    caf = resultat_net + dotations

    res["compte_resultat"] = pd.DataFrame({
        "Chiffre d'affaires": ca_total,
        "Achats / coûts directs": -achats_total,
        "Marge commerciale": marge_commerciale,
        "Charges externes (fixes)": -charges_fixes,
        "Charges de personnel": -charges_personnel,
        "Impôts et taxes (hors IS)": -autres_taxes,
        "EBE (Excédent Brut d'Exploitation)": ebe,
        "Dotations aux amortissements": -dotations,
        "Résultat d'exploitation": resultat_exploitation,
        "Charges financières (intérêts)": -interets,
        "Résultat avant impôt": resultat_avant_impot,
        "Impôt sur les sociétés": -is_du,
        "RESULTAT NET": resultat_net,
        "Capacité d'autofinancement (CAF)": caf,
    }).T
    res["resultat_net"] = resultat_net
    res["caf"] = caf
    res["is_du"] = is_du
    res["ebe"] = ebe

    # ---------- 8. BFR ----------
    bfr_par_annee = pd.Series(0.0, index=cols)
    for c in cols:
        bfr_c = 0.0
        for _, p in prod_ref.iterrows():
            nom = p["Produit / Service"]
            ca_p = ca_df.loc[ca_df["Produit / Service"] == nom, c]
            ca_p = float(ca_p.iloc[0]) if len(ca_p) else 0.0
            achat_p = ca_p * float(p["Taux de coût"])
            cc = float(p.get("Crédit client (jours)", 0) or 0)
            cf_j = float(p.get("Crédit fournisseur (jours)", 0) or 0)
            stock = float(p.get("Délai de stockage (jours)", 0) or 0)
            ca_ttc = ca_p * (1 + tva_rate)
            achat_ttc = achat_p * (1 + tva_rate)
            bfr_c += ca_ttc * cc / 360.0
            bfr_c -= achat_ttc * cf_j / 360.0
            bfr_c += achat_ttc * stock / 360.0
        bfr_par_annee[c] = bfr_c
    res["bfr"] = bfr_par_annee
    variation_bfr = bfr_par_annee.copy()
    prev = 0.0
    for c in cols:
        v = bfr_par_annee[c] - prev
        prev = bfr_par_annee[c]
        variation_bfr[c] = v
    res["variation_bfr"] = variation_bfr

    # ---------- 9. BILAN DE DEPART ----------
    invest_an1_corp = float(inv.loc[(inv.get("Catégorie") == "Corporel") & (inv.get("Année d'acquisition", 1) == 1), "Montant HT"].sum()) if not inv.empty else 0.0
    invest_an1_incorp = float(inv.loc[(inv.get("Catégorie") == "Incorporel") & (inv.get("Année d'acquisition", 1) == 1), "Montant HT"].sum()) if not inv.empty else 0.0
    invest_an1_fin = float(inv.loc[(inv.get("Catégorie") == "Financier") & (inv.get("Année d'acquisition", 1) == 1), "Montant HT"].sum()) if not inv.empty else 0.0
    bfr_depart = bfr_par_annee["Année 1"]
    actif_depart = invest_an1_corp + invest_an1_incorp + invest_an1_fin + bfr_depart
    capitaux_propres_depart = capital_annee["Année 1"]
    cc_depart = cc_annee["Année 1"]
    emprunts_depart = emprunt_nouveau["Année 1"]
    subventions_depart = subventions_annee["Année 1"]
    passif_depart = capitaux_propres_depart + cc_depart + emprunts_depart + subventions_depart
    ecart_depart = passif_depart - actif_depart  # excédent (+) ou découvert (-) de trésorerie de départ

    res["bilan_depart"] = {
        "immo_incorporelles": invest_an1_incorp,
        "immo_corporelles": invest_an1_corp,
        "immo_financieres": invest_an1_fin,
        "bfr_initial": bfr_depart,
        "total_actif": actif_depart,
        "capitaux_propres": capitaux_propres_depart,
        "comptes_courants": cc_depart,
        "emprunts": emprunts_depart,
        "subventions": subventions_depart,
        "total_passif": passif_depart,
        "ecart_tresorerie": ecart_depart,
    }
    res["tresorerie_initiale_projet"] = info.get("tresorerie_initiale", 0.0)

    # ---------- 10. PLAN DE FINANCEMENT ----------
    besoins = pd.DataFrame({
        "Investissements incorporels": invest_par_categorie.loc["Incorporel"],
        "Investissements corporels": invest_par_categorie.loc["Corporel"],
        "Investissements financiers": invest_par_categorie.loc["Financier"],
        "Remboursement du capital emprunté": remboursement_capital,
        "Distribution de dividendes": dividendes_annee,
        "Variation du BFR": variation_bfr,
    }).T
    total_besoins = besoins.sum(axis=0)

    ressources = pd.DataFrame({
        "Capital / apports": capital_annee,
        "Comptes courants associés": cc_annee,
        "Subventions": subventions_annee,
        "Nouveaux emprunts": emprunt_nouveau,
        "Capacité d'autofinancement (CAF)": caf,
    }).T
    total_ressources = ressources.sum(axis=0)

    ecart_annuel = total_ressources - total_besoins
    # Le bilan de départ est une photographie informative à t=0 ; les montants
    # d'investissement/financement de l'Année 1 qu'il contient sont les mêmes
    # que ceux déjà comptés dans les besoins/ressources de l'Année 1 ci-dessus.
    # On ne les additionne donc pas une seconde fois : la trésorerie cumulée
    # démarre uniquement de la trésorerie initiale saisie par l'utilisateur.
    ecart_cumule = ecart_annuel.cumsum() + res["tresorerie_initiale_projet"]

    res["plan_financement_besoins"] = besoins
    res["plan_financement_ressources"] = ressources
    res["plan_financement_total_besoins"] = total_besoins
    res["plan_financement_total_ressources"] = total_ressources
    res["plan_financement_ecart_annuel"] = ecart_annuel
    res["plan_financement_ecart_cumule"] = ecart_cumule
    res["tresorerie_fin_annee"] = ecart_cumule

    # ---------- 11. BILANS SUCCESSIFS ----------
    bilans = {}
    capital_cumule = 0.0
    cc_cumule = 0.0
    subv_cumule = 0.0
    reserves_cumulees = 0.0
    for y in annees:
        col = f"Année {y}"
        capital_cumule += capital_annee[col]
        cc_cumule += cc_annee[col]
        subv_cumule += subventions_annee[col]
        reserves_cumulees += resultat_net[col] - dividendes_annee[col]
        immo_nette = res["vnc_totale"][col]
        tresorerie = ecart_cumule[col]
        actif_immo = immo_nette
        actif_bfr = bfr_par_annee[col]
        actif_tresorerie = max(tresorerie, 0.0)
        decouvert = max(-tresorerie, 0.0)
        total_actif = actif_immo + actif_bfr + actif_tresorerie
        capitaux_propres = capital_cumule + reserves_cumulees
        total_passif = capitaux_propres + cc_cumule + subv_cumule + capital_restant_du[col] + decouvert
        bilans[col] = {
            "Immobilisations nettes": actif_immo,
            "BFR": actif_bfr,
            "Trésorerie / disponibilités": actif_tresorerie,
            "TOTAL ACTIF": total_actif,
            "Capitaux propres": capitaux_propres,
            "Comptes courants associés": cc_cumule,
            "Subventions": subv_cumule,
            "Emprunts (capital restant dû)": capital_restant_du[col],
            "Découvert bancaire": decouvert,
            "TOTAL PASSIF": total_passif,
        }
    res["bilans"] = pd.DataFrame(bilans)

    # ---------- 12. TRESORERIE MENSUELLE (Année 1, simplifiée) ----------
    ca_mensuel_pct = projet.get("ca_mensuel_pct")
    tresorerie_mensuelle = None
    if ca_mensuel_pct is not None and not ca_mensuel_pct.empty:
        enc_mensuel = pd.Series(0.0, index=MOIS)
        for produit in ca_mensuel_pct.index:
            ca_an1 = ca_df.loc[ca_df["Produit / Service"] == produit, "Année 1"]
            ca_an1 = float(ca_an1.iloc[0]) if len(ca_an1) else 0.0
            for m in MOIS:
                pct = float(ca_mensuel_pct.loc[produit, m]) if m in ca_mensuel_pct.columns else 100 / 12
                enc_mensuel[m] += ca_an1 * (1 + tva_rate) * pct / 100.0

        achats_an1 = achats_total["Année 1"]
        charges_fixes_an1 = charges_fixes["Année 1"]
        charges_personnel_an1 = charges_personnel["Année 1"]
        dec_exploitation_mensuel = pd.Series(
            (achats_an1 * (1 + tva_rate) + charges_fixes_an1 * (1 + tva_rate)) / 12 + charges_personnel_an1 / 12,
            index=MOIS,
        )

        apports_janvier = (capital_annee["Année 1"] + cc_annee["Année 1"]
                            + subventions_annee["Année 1"] + emprunt_nouveau["Année 1"])
        invest_janvier = invest_par_annee["Année 1"] * (1 + tva_rate)
        remb_mensuel = remboursement_capital["Année 1"] / 12 + interets["Année 1"] / 12

        solde = res["tresorerie_initiale_projet"]
        lignes = []
        for i, m in enumerate(MOIS):
            enc = enc_mensuel[m] + (apports_janvier if i == 0 else 0.0)
            dec = dec_exploitation_mensuel[m] + remb_mensuel + (invest_janvier if i == 0 else 0.0)
            solde = solde + enc - dec
            lignes.append({"Mois": m, "Encaissements": enc, "Décaissements": dec, "Solde de trésorerie": solde})
        tresorerie_mensuelle = pd.DataFrame(lignes).set_index("Mois")
    res["tresorerie_mensuelle_annee1"] = tresorerie_mensuelle

    # ---------- 13. RATIOS ----------
    ratios = {}
    for c in cols:
        ca_c = ca_total[c]
        ratios.setdefault("Taux de marge commerciale", {})[c] = (marge_commerciale[c] / ca_c) if ca_c else 0.0
        ratios.setdefault("Taux de marge nette", {})[c] = (resultat_net[c] / ca_c) if ca_c else 0.0
        ratios.setdefault("Taux d'EBE / CA", {})[c] = (ebe[c] / ca_c) if ca_c else 0.0
        total_actif_c = res["bilans"][c]["TOTAL ACTIF"] if c in res["bilans"].columns else np.nan
        cp_c = res["bilans"][c]["Capitaux propres"] if c in res["bilans"].columns else np.nan
        ratios.setdefault("Autonomie financière (CP / Total bilan)", {})[c] = (cp_c / total_actif_c) if total_actif_c else 0.0
        ratios.setdefault("Capacité de remboursement (dettes fin. / CAF)", {})[c] = (
            capital_restant_du[c] / caf[c] if caf[c] not in (0, None) and not np.isnan(caf[c]) else np.nan
        )
        charges_var_taux = 1 - (marge_commerciale[c] / ca_c if ca_c else 0)
        seuil = (charges_fixes[c] + charges_personnel[c] + dotations[c] + interets[c] + autres_taxes[c])
        taux_mcv = (marge_commerciale[c] / ca_c) if ca_c else 0
        ratios.setdefault("Seuil de rentabilité (CA)", {})[c] = (seuil / taux_mcv) if taux_mcv else np.nan
    res["ratios"] = pd.DataFrame(ratios).T

    return res
