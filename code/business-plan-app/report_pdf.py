"""
Génération du rapport complet des états financiers au format PDF.
"""
import io
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, HRFlowable,
)

PRIMARY = colors.HexColor("#1f3864")
ACCENT = colors.HexColor("#2e75b6")
LIGHT = colors.HexColor("#eaf1fb")


def _fmt(v, devise="€"):
    try:
        return f"{v:,.0f} {devise}".replace(",", " ")
    except (TypeError, ValueError):
        return str(v)


def _fmt_pct(v):
    try:
        return f"{v * 100:,.1f} %"
    except (TypeError, ValueError):
        return str(v)


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle(name="TitrePrincipal", fontSize=24, leading=28,
                           textColor=PRIMARY, alignment=TA_CENTER, spaceAfter=10, fontName="Helvetica-Bold"))
    ss.add(ParagraphStyle(name="SousTitre", fontSize=13, leading=16,
                           textColor=colors.HexColor("#444444"), alignment=TA_CENTER, spaceAfter=6))
    ss.add(ParagraphStyle(name="SectionTitre", fontSize=15, leading=18, textColor=PRIMARY,
                           spaceBefore=14, spaceAfter=8, fontName="Helvetica-Bold"))
    ss.add(ParagraphStyle(name="SousSectionTitre", fontSize=11.5, leading=14, textColor=ACCENT,
                           spaceBefore=8, spaceAfter=4, fontName="Helvetica-Bold"))
    ss.add(ParagraphStyle(name="Corps", fontSize=9.5, leading=13, alignment=TA_LEFT))
    ss.add(ParagraphStyle(name="Note", fontSize=8, leading=11, textColor=colors.grey))
    return ss


def _table_from_df(df, devise="€", pct_rows=None, first_col_header="", highlight_last_rows=None):
    pct_rows = pct_rows or []
    highlight_last_rows = highlight_last_rows or []
    header = [first_col_header] + list(df.columns)
    data = [header]
    for idx, row in df.iterrows():
        line = [str(idx)]
        for c in df.columns:
            v = row[c]
            if idx in pct_rows:
                line.append(_fmt_pct(v))
            else:
                line.append(_fmt(v, devise))
        data.append(line)

    n_cols = len(header)
    col_widths = [6.2 * cm] + [(17.4 * cm - 6.2 * cm) / (n_cols - 1)] * (n_cols - 1)
    t = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.3),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d4e3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i, idx in enumerate(df.index, start=1):
        if idx in highlight_last_rows:
            style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#d7e3f5")))
            style.append(("FONTNAME", (0, i), (-1, i), "Helvetica-Bold"))
    t.setStyle(TableStyle(style))
    return t


def _fig_to_image(fig, width=16.5 * cm):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    h = width * 0.5
    return Image(buf, width=width, height=h)


def _bar_chart(categories, series_dict, title, ylabel="€"):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = range(len(categories))
    width = 0.8 / max(len(series_dict), 1)
    colors_cycle = ["#1f3864", "#2e75b6", "#8faadc", "#c9d4e3", "#e97132"]
    for i, (name, vals) in enumerate(series_dict.items()):
        ax.bar([xi + i * width for xi in x], vals, width=width, label=name,
               color=colors_cycle[i % len(colors_cycle)])
    ax.set_xticks([xi + width * (len(series_dict) - 1) / 2 for xi in x])
    ax.set_xticklabels(categories)
    ax.set_title(title, fontsize=12, color="#1f3864", fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.legend(fontsize=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return fig


def _line_chart(categories, series_dict, title, ylabel="€"):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    colors_cycle = ["#1f3864", "#2e75b6", "#e97132", "#548235"]
    for i, (name, vals) in enumerate(series_dict.items()):
        ax.plot(categories, vals, marker="o", label=name, color=colors_cycle[i % len(colors_cycle)], linewidth=2)
    ax.set_title(title, fontsize=12, color="#1f3864", fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.axhline(0, color="#888888", linewidth=0.8)
    ax.legend(fontsize=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return fig


def build_pdf_report(projet, res):
    info = projet["info"]
    devise = info.get("devise", "€")
    cols = res["cols"]
    calendar_years = res["calendar_years"]
    ss = _styles()
    story = []

    # ---------------- PAGE DE GARDE ----------------
    story.append(Spacer(1, 4 * cm))
    story.append(Paragraph("RAPPORT FINANCIER PRÉVISIONNEL", ss["TitrePrincipal"]))
    story.append(Paragraph(info.get("nom_projet", "Projet"), ss["SousTitre"]))
    if info.get("porteur"):
        story.append(Paragraph(f"Porteur de projet : {info['porteur']}", ss["SousTitre"]))
    if info.get("secteur"):
        story.append(Paragraph(f"Secteur d'activité : {info['secteur']}", ss["SousTitre"]))
    story.append(Spacer(1, 1 * cm))
    story.append(HRFlowable(width="60%", thickness=1, color=ACCENT, hAlign="CENTER"))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(
        f"Étude prévisionnelle sur {info.get('duree_annees', 3)} ans "
        f"({calendar_years[0]} - {calendar_years[-1]})", ss["SousTitre"]))
    story.append(Paragraph(f"Document généré le {datetime.now().strftime('%d/%m/%Y')}", ss["Note"]))
    story.append(PageBreak())

    # ---------------- SOMMAIRE / SYNTHESE ----------------
    story.append(Paragraph("1. Synthèse du projet", ss["SectionTitre"]))
    ca1 = res["ca_total"][cols[0]]
    ca_last = res["ca_total"][cols[-1]]
    rn_last = res["resultat_net"][cols[-1]]
    caf_last = res["caf"][cols[-1]]
    synth_data = [
        ["Indicateur", "Valeur"],
        [f"Chiffre d'affaires {calendar_years[0]}", _fmt(ca1, devise)],
        [f"Chiffre d'affaires {calendar_years[-1]}", _fmt(ca_last, devise)],
        [f"Résultat net {calendar_years[-1]}", _fmt(rn_last, devise)],
        [f"Capacité d'autofinancement {calendar_years[-1]}", _fmt(caf_last, devise)],
        ["Investissement total sur la période", _fmt(res["invest_par_annee"].sum(), devise)],
        ["Trésorerie de départ (bilan d'ouverture)", _fmt(res["bilan_depart"]["ecart_tresorerie"], devise)],
        [f"Trésorerie cumulée fin {calendar_years[-1]}", _fmt(res["tresorerie_fin_annee"][cols[-1]], devise)],
    ]
    t = Table(synth_data, colWidths=[9 * cm, 8.4 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d4e3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.4 * cm))

    fig = _line_chart(calendar_years,
                       {"Chiffre d'affaires": res["ca_total"].values,
                        "Résultat net": res["resultat_net"].values,
                        "CAF": res["caf"].values},
                       "Évolution CA / Résultat net / CAF", ylabel=devise)
    story.append(_fig_to_image(fig))
    story.append(PageBreak())

    # ---------------- HYPOTHESES ----------------
    story.append(Paragraph("2. Hypothèses générales", ss["SectionTitre"]))
    hyp_txt = (
        f"Durée de l'étude prévisionnelle : {info.get('duree_annees')} ans "
        f"({', '.join(str(y) for y in calendar_years)}).<br/>"
        f"Devise : {devise}.<br/>"
        f"Entreprise soumise à l'impôt sur les sociétés : "
        f"{'Oui' if info.get('soumis_is') else 'Non'}"
        + (f" (taux : {', '.join(f'{t}%' for t in info.get('taux_is', []))})" if info.get('soumis_is') else "")
        + f".<br/>Assujettie à la TVA : {'Oui' if info.get('assujetti_tva') else 'Non'}"
        + (f" (taux : {info.get('taux_tva')}%)" if info.get('assujetti_tva') else "") + "."
    )
    story.append(Paragraph(hyp_txt, ss["Corps"]))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph("Produits / services proposés", ss["SousSectionTitre"]))
    prod = projet["produits"].copy()
    prod_disp = prod[["Produit / Service", "Prix de vente unitaire HT",
                       "Coût d'achat / revient unitaire HT", "Crédit client (jours)",
                       "Crédit fournisseur (jours)", "Délai de stockage (jours)"]].set_index("Produit / Service")
    story.append(_table_from_df(prod_disp, devise=devise, first_col_header="Produit / Service"))
    story.append(PageBreak())

    # ---------------- CHIFFRE D'AFFAIRES ----------------
    story.append(Paragraph("3. Chiffre d'affaires prévisionnel", ss["SectionTitre"]))
    ca_disp = res["ca_par_produit"].set_index("Produit / Service")
    ca_disp.loc["TOTAL"] = ca_disp.sum(numeric_only=True)
    story.append(_table_from_df(ca_disp, devise=devise, first_col_header="Produit / Service",
                                 highlight_last_rows=["TOTAL"]))
    story.append(Spacer(1, 0.35 * cm))
    fig = _bar_chart(calendar_years, {"Chiffre d'affaires": res["ca_total"].values,
                                       "Achats / coûts directs": res["achats_total"].values,
                                       "Marge commerciale": res["marge_commerciale"].values},
                      "Chiffre d'affaires, achats et marge commerciale", ylabel=devise)
    story.append(_fig_to_image(fig))
    story.append(PageBreak())

    # ---------------- COMPTE DE RESULTAT ----------------
    story.append(Paragraph("4. Compte de résultat prévisionnel", ss["SectionTitre"]))
    cr = res["compte_resultat"].copy()
    story.append(_table_from_df(cr, devise=devise, first_col_header="Postes",
                                 highlight_last_rows=["RESULTAT NET", "Capacité d'autofinancement (CAF)"]))
    story.append(PageBreak())

    # ---------------- INVESTISSEMENTS ----------------
    story.append(Paragraph("5. Investissements et amortissements", ss["SectionTitre"]))
    inv_cat = res["invest_par_categorie"].copy()
    inv_cat.loc["TOTAL"] = inv_cat.sum(numeric_only=True)
    story.append(_table_from_df(inv_cat, devise=devise, first_col_header="Catégorie",
                                 highlight_last_rows=["TOTAL"]))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph("Dotations aux amortissements par an", ss["SousSectionTitre"]))
    dot_df = res["dotations_amortissements"].to_frame().T
    dot_df.index = ["Dotations"]
    story.append(_table_from_df(dot_df, devise=devise, first_col_header=""))
    story.append(PageBreak())

    # ---------------- FINANCEMENT ----------------
    story.append(Paragraph("6. Plan de financement", ss["SectionTitre"]))
    story.append(Paragraph("Besoins", ss["SousSectionTitre"]))
    besoins = res["plan_financement_besoins"].copy()
    besoins.loc["TOTAL DES BESOINS"] = res["plan_financement_total_besoins"]
    story.append(_table_from_df(besoins, devise=devise, first_col_header="Besoins",
                                 highlight_last_rows=["TOTAL DES BESOINS"]))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph("Ressources", ss["SousSectionTitre"]))
    ressources = res["plan_financement_ressources"].copy()
    ressources.loc["TOTAL DES RESSOURCES"] = res["plan_financement_total_ressources"]
    story.append(_table_from_df(ressources, devise=devise, first_col_header="Ressources",
                                 highlight_last_rows=["TOTAL DES RESSOURCES"]))
    story.append(Spacer(1, 0.3 * cm))
    ecarts = res["plan_financement_ecart_annuel"].to_frame(name="Écart annuel").T
    ecarts.loc["Trésorerie cumulée"] = res["plan_financement_ecart_cumule"]
    story.append(_table_from_df(ecarts, devise=devise, first_col_header="",
                                 highlight_last_rows=["Trésorerie cumulée"]))
    story.append(PageBreak())

    # ---------------- BILAN DE DEPART & BILANS ----------------
    story.append(Paragraph("7. Bilan de départ", ss["SectionTitre"]))
    bd = res["bilan_depart"]
    bd_data = [
        ["ACTIF", devise, "PASSIF", devise],
        ["Immobilisations incorporelles", _fmt(bd["immo_incorporelles"], ""), "Capitaux propres", _fmt(bd["capitaux_propres"], "")],
        ["Immobilisations corporelles", _fmt(bd["immo_corporelles"], ""), "Comptes courants associés", _fmt(bd["comptes_courants"], "")],
        ["Immobilisations financières", _fmt(bd["immo_financieres"], ""), "Emprunts", _fmt(bd["emprunts"], "")],
        ["Besoin en fonds de roulement", _fmt(bd["bfr_initial"], ""), "Subventions", _fmt(bd["subventions"], "")],
        ["TOTAL ACTIF", _fmt(bd["total_actif"], ""), "TOTAL PASSIF", _fmt(bd["total_passif"], "")],
        ["Écart (excédent de trésorerie si positif)", _fmt(bd["ecart_tresorerie"], ""), "", ""],
    ]
    t = Table(bd_data, colWidths=[6.3 * cm, 2.4 * cm, 6.3 * cm, 2.4 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d4e3")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ALIGN", (3, 0), (3, -1), "RIGHT"),
        ("BACKGROUND", (0, 5), (-1, 5), colors.HexColor("#d7e3f5")),
        ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph("Bilans prévisionnels de fin d'exercice", ss["SousSectionTitre"]))
    bilans = res["bilans"].copy()
    story.append(_table_from_df(bilans, devise=devise, first_col_header="Postes",
                                 highlight_last_rows=["TOTAL ACTIF", "TOTAL PASSIF"]))
    story.append(PageBreak())

    # ---------------- BFR ----------------
    story.append(Paragraph("8. Besoin en fonds de roulement (BFR)", ss["SectionTitre"]))
    bfr_df = res["bfr"].to_frame(name="BFR").T
    bfr_df.loc["Variation du BFR"] = res["variation_bfr"]
    story.append(_table_from_df(bfr_df, devise=devise, first_col_header="", highlight_last_rows=["BFR"]))
    story.append(PageBreak())

    # ---------------- TRESORERIE MENSUELLE ----------------
    tresorerie_m = res.get("tresorerie_mensuelle_annee1")
    if tresorerie_m is not None:
        story.append(Paragraph(f"9. Plan de trésorerie mensuel — {calendar_years[0]}", ss["SectionTitre"]))
        story.append(Paragraph(
            "Hypothèse simplificatrice : les encaissements sont supposés intervenir le mois de "
            "facturation (le décalage lié aux délais clients/fournisseurs est pris en compte au "
            "niveau annuel dans le calcul du BFR ci-dessus).", ss["Note"]))
        story.append(Spacer(1, 0.2 * cm))
        story.append(_table_from_df(tresorerie_m.T, devise=devise, first_col_header="",
                                     highlight_last_rows=["Solde de trésorerie"]))
        story.append(Spacer(1, 0.3 * cm))
        fig = _line_chart(list(tresorerie_m.index), {"Solde de trésorerie": tresorerie_m["Solde de trésorerie"].values},
                           f"Évolution de la trésorerie — {calendar_years[0]}", ylabel=devise)
        story.append(_fig_to_image(fig))
        story.append(PageBreak())

    # ---------------- RATIOS ----------------
    story.append(Paragraph("10. Ratios et indicateurs clés", ss["SectionTitre"]))
    ratios = res["ratios"].copy()
    ratio_disp = ratios.copy().astype(object)
    for r in ["Taux de marge commerciale", "Taux de marge nette", "Taux d'EBE / CA", "Autonomie financière (CP / Total bilan)"]:
        if r in ratio_disp.index:
            for c in cols:
                ratio_disp.loc[r, c] = _fmt_pct(ratios.loc[r, c])
    for r in ["Capacité de remboursement (dettes fin. / CAF)"]:
        if r in ratio_disp.index:
            for c in cols:
                v = ratios.loc[r, c]
                ratio_disp.loc[r, c] = f"{v:,.2f}" if v == v else "n/a"
    for r in ["Seuil de rentabilité (CA)"]:
        if r in ratio_disp.index:
            for c in cols:
                v = ratios.loc[r, c]
                ratio_disp.loc[r, c] = _fmt(v, devise) if v == v else "n/a"
    header = [""] + cols
    data = [header]
    for idx in ratio_disp.index:
        data.append([idx] + [ratio_disp.loc[idx, c] for c in cols])
    n_cols = len(header)
    col_widths = [7.5 * cm] + [(17.4 * cm - 7.5 * cm) / (n_cols - 1)] * (n_cols - 1)
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d4e3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(
        "Avertissement : ce document est une simulation prévisionnelle établie à partir des "
        "hypothèses saisies par l'utilisateur. Il ne constitue ni un conseil comptable, ni un "
        "conseil fiscal, ni un conseil en investissement, et doit être validé par un professionnel "
        "(expert-comptable, conseiller bancaire) avant toute décision.", ss["Note"]))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                             leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                             topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                             title=f"Rapport financier - {info.get('nom_projet', 'Projet')}")
    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
