import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime

from data_model import default_projet, ensure_annees_columns, MOIS, CATEGORIES_INVEST
from compute import compute_all
from report_pdf import build_pdf_report

st.set_page_config(page_title="Générateur de Business Plan Financier", page_icon="📊", layout="wide")

# ----------------------------------------------------------------------------
# INITIALISATION DE L'ETAT
# ----------------------------------------------------------------------------
if "projet" not in st.session_state:
    st.session_state.projet = default_projet()

projet = st.session_state.projet


def sync_annees():
    """Adapte les tableaux qui dépendent du nombre d'années du projet."""
    n = int(projet["info"]["duree_annees"])
    projet["ca_annuel"] = ensure_annees_columns(projet["ca_annuel"], n)
    keep = ["Produit / Service"] + [f"Année {i}" for i in range(1, n + 1)]
    projet["ca_annuel"] = projet["ca_annuel"][[c for c in keep if c in projet["ca_annuel"].columns]]


def sync_produits_ca():
    """Aligne les tableaux CA / BFR avec la liste des produits saisis."""
    noms = list(projet["produits"]["Produit / Service"].dropna().unique())
    n = int(projet["info"]["duree_annees"])
    annee_cols = [f"Année {i}" for i in range(1, n + 1)]

    ca = projet["ca_annuel"].set_index("Produit / Service") if "Produit / Service" in projet["ca_annuel"].columns else projet["ca_annuel"]
    ca = ca.reindex(noms)
    for c in annee_cols:
        if c not in ca.columns:
            ca[c] = 0.0
        ca[c] = ca[c].fillna(0.0)
    ca = ca[annee_cols]
    ca.index.name = "Produit / Service"
    projet["ca_annuel"] = ca.reset_index()

    pct = projet["ca_mensuel_pct"].reindex(noms)
    for m in MOIS:
        if m not in pct.columns:
            pct[m] = 100 / 12
        pct[m] = pct[m].fillna(100 / 12)
    projet["ca_mensuel_pct"] = pct[MOIS]


def money(v, devise="€"):
    try:
        return f"{v:,.0f} {devise}".replace(",", " ")
    except (TypeError, ValueError):
        return str(v)


# ----------------------------------------------------------------------------
# NAVIGATION
# ----------------------------------------------------------------------------
PAGES = [
    "🏠 Accueil",
    "📋 Hypothèses générales",
    "💰 Chiffre d'affaires",
    "🏗️ Investissements",
    "🏦 Financement",
    "👥 Charges de personnel",
    "🧾 Charges fixes & taxes",
    "📈 États financiers",
    "📄 Rapport complet (PDF)",
]

st.sidebar.title("📊 Business Plan Financier")
st.sidebar.caption(f"Projet : **{projet['info']['nom_projet']}**")
page = st.sidebar.radio("Navigation", PAGES, label_visibility="collapsed")

st.sidebar.divider()
c1, c2 = st.sidebar.columns(2)
if c1.button("🔄 Réinitialiser", use_container_width=True):
    st.session_state.projet = default_projet()
    st.rerun()

import io
import pickle
buf = io.BytesIO()
pickle.dump(projet, buf)
c2.download_button("💾 Sauver", data=buf.getvalue(), file_name="business_plan.bpk",
                    use_container_width=True)

uploaded = st.sidebar.file_uploader("📂 Charger un projet (.bpk)", type=["bpk"])
if uploaded is not None:
    try:
        st.session_state.projet = pickle.load(uploaded)
        st.sidebar.success("Projet chargé.")
        st.rerun()
    except Exception as e:
        st.sidebar.error(f"Erreur de chargement : {e}")

# ----------------------------------------------------------------------------
# PAGE : ACCUEIL
# ----------------------------------------------------------------------------
if page == "🏠 Accueil":
    st.title("📊 Générateur de Business Plan Financier")
    st.markdown(
        "Cette application vous permet de construire les **états financiers prévisionnels complets** "
        "de n'importe quel projet d'entreprise, puis de générer un **rapport PDF professionnel** — "
        "à la manière d'un dossier de business plan classique (hypothèses, chiffre d'affaires, "
        "investissements, financement, compte de résultat, bilan, plan de financement, trésorerie, BFR, ratios)."
    )
    st.info(
        "👉 Renseignez les sections dans l'ordre du menu à gauche : Hypothèses, Chiffre d'affaires, "
        "Investissements, Financement, Personnel, Charges fixes. Les états financiers se calculent "
        "**automatiquement**, puis vous pourrez télécharger le rapport complet au format PDF."
    )
    st.divider()
    col1, col2, col3 = st.columns(3)
    n = int(projet["info"]["duree_annees"])
    try:
        res = compute_all(projet)
        col1.metric("Chiffre d'affaires Année 1", money(res["ca_total"]["Année 1"], projet["info"]["devise"]))
        col2.metric(f"Résultat net Année {n}", money(res["resultat_net"][f"Année {n}"], projet["info"]["devise"]))
        col3.metric(f"Trésorerie fin Année {n}", money(res["tresorerie_fin_annee"][f"Année {n}"], projet["info"]["devise"]))
    except Exception:
        st.warning("Complétez les sections pour voir apparaître la synthèse.")
    st.divider()
    st.subheader("Structure du rapport généré")
    st.markdown("""
1. **Synthèse** du projet
2. **Hypothèses générales** (durée, fiscalité, produits/services)
3. **Chiffre d'affaires** prévisionnel détaillé
4. **Compte de résultat** prévisionnel
5. **Investissements & amortissements**
6. **Plan de financement** (besoins / ressources)
7. **Bilan de départ** et **bilans prévisionnels**
8. **Besoin en fonds de roulement (BFR)**
9. **Plan de trésorerie mensuel** (année 1)
10. **Ratios et indicateurs clés**
""")

# ----------------------------------------------------------------------------
# PAGE : HYPOTHESES
# ----------------------------------------------------------------------------
elif page == "📋 Hypothèses générales":
    st.title("📋 Hypothèses générales")

    st.subheader("Informations générales")
    c1, c2 = st.columns(2)
    projet["info"]["nom_projet"] = c1.text_input("Nom du projet", projet["info"]["nom_projet"])
    projet["info"]["porteur"] = c2.text_input("Porteur de projet", projet["info"]["porteur"])
    c1, c2, c3 = st.columns(3)
    projet["info"]["secteur"] = c1.text_input("Secteur d'activité", projet["info"]["secteur"])
    projet["info"]["duree_annees"] = c2.slider("Durée de l'étude (années)", 1, 5, int(projet["info"]["duree_annees"]))
    projet["info"]["devise"] = c3.selectbox("Devise", ["€", "$", "CHF", "£"],
                                             index=["€", "$", "CHF", "£"].index(projet["info"]["devise"])
                                             if projet["info"]["devise"] in ["€", "$", "CHF", "£"] else 0)
    c1, c2 = st.columns(2)
    projet["info"]["annee_1"] = c1.number_input("Année de démarrage (Année 1)", min_value=2000, max_value=2100,
                                                 value=int(projet["info"]["annee_1"]), step=1)
    projet["info"]["tresorerie_initiale"] = c2.number_input("Trésorerie disponible au démarrage",
                                                              value=float(projet["info"]["tresorerie_initiale"]), step=100.0)
    sync_annees()

    st.divider()
    st.subheader("Fiscalité")
    c1, c2 = st.columns(2)
    projet["info"]["soumis_is"] = c1.toggle("Entreprise soumise à l'impôt sur les sociétés (IS)",
                                             value=projet["info"]["soumis_is"])
    projet["info"]["assujetti_tva"] = c2.toggle("Entreprise assujettie à la TVA", value=projet["info"]["assujetti_tva"])
    if projet["info"]["assujetti_tva"]:
        projet["info"]["taux_tva"] = st.number_input("Taux de TVA moyen (%)", value=float(projet["info"]["taux_tva"]),
                                                       min_value=0.0, max_value=100.0, step=0.5)
    if projet["info"]["soumis_is"]:
        n = int(projet["info"]["duree_annees"])
        taux = list(projet["info"]["taux_is"])
        while len(taux) < n:
            taux.append(taux[-1] if taux else 15.0)
        taux = taux[:n]
        cols = st.columns(n)
        for i in range(n):
            taux[i] = cols[i].number_input(f"Taux IS Année {i+1} (%)", value=float(taux[i]),
                                            min_value=0.0, max_value=100.0, step=1.0, key=f"is_{i}")
        projet["info"]["taux_is"] = taux

    st.divider()
    st.subheader("Produits / Services proposés")
    st.caption("Ces informations serviront de référence pour calculer les marges et le BFR (délais de paiement, stockage).")
    projet["produits"] = st.data_editor(
        projet["produits"], num_rows="dynamic", use_container_width=True, key="editor_produits",
        column_config={
            "Prix de vente unitaire HT": st.column_config.NumberColumn(format="%.2f"),
            "Coût d'achat / revient unitaire HT": st.column_config.NumberColumn(format="%.2f"),
            "Crédit client (jours)": st.column_config.NumberColumn(format="%d"),
            "Crédit fournisseur (jours)": st.column_config.NumberColumn(format="%d"),
            "Délai de stockage (jours)": st.column_config.NumberColumn(format="%d"),
        },
    )
    sync_produits_ca()

# ----------------------------------------------------------------------------
# PAGE : CHIFFRE D'AFFAIRES
# ----------------------------------------------------------------------------
elif page == "💰 Chiffre d'affaires":
    st.title("💰 Chiffre d'affaires prévisionnel")
    sync_produits_ca()
    n = int(projet["info"]["duree_annees"])
    annee_cols = [f"Année {i}" for i in range(1, n + 1)]

    st.subheader("Chiffre d'affaires HT par produit/service et par année")
    st.caption("Saisissez le chiffre d'affaires hors taxes prévisionnel pour chaque produit/service et chaque année.")
    edited = st.data_editor(
        projet["ca_annuel"], use_container_width=True, key="editor_ca",
        disabled=["Produit / Service"],
        column_config={c: st.column_config.NumberColumn(format="%.0f") for c in annee_cols},
    )
    projet["ca_annuel"] = edited

    st.divider()
    st.subheader("Répartition mensuelle du CA — Année 1 (en %)")
    st.caption("La somme par produit doit être égale à 100%. Utilisée pour le plan de trésorerie mensuel.")
    pct_edited = st.data_editor(projet["ca_mensuel_pct"], use_container_width=True, key="editor_ca_pct",
                                 column_config={m: st.column_config.NumberColumn(format="%.1f") for m in MOIS})
    projet["ca_mensuel_pct"] = pct_edited
    totals = pct_edited.sum(axis=1)
    for prod, tot in totals.items():
        if abs(tot - 100) > 0.5:
            st.warning(f"⚠️ La répartition mensuelle de **{prod}** totalise {tot:.1f}% (devrait faire 100%).")

    if st.button("↔️ Répartir équitablement sur 12 mois"):
        projet["ca_mensuel_pct"][MOIS] = 100 / 12
        st.rerun()

    st.divider()
    try:
        res = compute_all(projet)
        st.subheader("Aperçu")
        fig = go.Figure()
        fig.add_bar(x=res["calendar_years"], y=res["ca_total"].values, name="Chiffre d'affaires")
        fig.add_bar(x=res["calendar_years"], y=res["achats_total"].values, name="Achats directs")
        fig.add_trace(go.Scatter(x=res["calendar_years"], y=res["marge_commerciale"].values,
                                  name="Marge commerciale", mode="lines+markers"))
        fig.update_layout(barmode="group", height=400)
        st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.error(f"Erreur de calcul : {e}")

# ----------------------------------------------------------------------------
# PAGE : INVESTISSEMENTS
# ----------------------------------------------------------------------------
elif page == "🏗️ Investissements":
    st.title("🏗️ Investissements et amortissements")
    st.caption("Renseignez chaque investissement : sa catégorie, son montant HT, l'année d'acquisition et la durée d'amortissement.")
    n = int(projet["info"]["duree_annees"])
    edited = st.data_editor(
        projet["investissements"], num_rows="dynamic", use_container_width=True, key="editor_invest",
        column_config={
            "Catégorie": st.column_config.SelectboxColumn(options=CATEGORIES_INVEST),
            "Montant HT": st.column_config.NumberColumn(format="%.2f"),
            "Année d'acquisition": st.column_config.NumberColumn(format="%d", min_value=1, max_value=n),
            "Durée d'amortissement (années)": st.column_config.NumberColumn(format="%.1f", min_value=1.0),
        },
    )
    projet["investissements"] = edited

    st.divider()
    try:
        res = compute_all(projet)
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Investissements par catégorie et par année")
            st.dataframe(res["invest_par_categorie"].style.format("{:,.0f}"), use_container_width=True)
        with col2:
            st.subheader("Dotations aux amortissements")
            st.dataframe(res["dotations_amortissements"].to_frame("Dotations").T.style.format("{:,.0f}"),
                         use_container_width=True)
        fig = go.Figure()
        for cat in res["invest_par_categorie"].index:
            fig.add_bar(x=res["calendar_years"], y=res["invest_par_categorie"].loc[cat].values, name=cat)
        fig.update_layout(barmode="stack", title="Investissements par catégorie", height=380)
        st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.error(f"Erreur de calcul : {e}")

# ----------------------------------------------------------------------------
# PAGE : FINANCEMENT
# ----------------------------------------------------------------------------
elif page == "🏦 Financement":
    st.title("🏦 Financement du projet")
    n = int(projet["info"]["duree_annees"])

    tabs = st.tabs(["Capital", "Comptes courants associés", "Subventions", "Emprunts", "Dividendes"])
    with tabs[0]:
        st.caption("Apports en capital (capital social).")
        projet["capital"] = st.data_editor(projet["capital"], num_rows="dynamic", use_container_width=True,
                                            key="editor_capital",
                                            column_config={"Année": st.column_config.NumberColumn(format="%d", min_value=1, max_value=n)})
    with tabs[1]:
        st.caption("Sommes prêtées à la société par les associés.")
        projet["comptes_courants"] = st.data_editor(projet["comptes_courants"], num_rows="dynamic",
                                                      use_container_width=True, key="editor_cc",
                                                      column_config={"Année": st.column_config.NumberColumn(format="%d", min_value=1, max_value=n)})
    with tabs[2]:
        st.caption("Subventions et aides diverses.")
        projet["subventions"] = st.data_editor(projet["subventions"], num_rows="dynamic",
                                                 use_container_width=True, key="editor_subv",
                                                 column_config={"Année": st.column_config.NumberColumn(format="%d", min_value=1, max_value=n)})
    with tabs[3]:
        st.caption("Emprunts bancaires — amortissement linéaire du capital, intérêts calculés sur le capital restant dû.")
        projet["emprunts"] = st.data_editor(projet["emprunts"], num_rows="dynamic", use_container_width=True,
                                             key="editor_emprunts",
                                             column_config={"Année de départ": st.column_config.NumberColumn(format="%d", min_value=1, max_value=n)})
    with tabs[4]:
        st.caption("Dividendes distribués aux associés.")
        projet["dividendes"] = st.data_editor(projet["dividendes"], num_rows="dynamic", use_container_width=True,
                                               key="editor_div",
                                               column_config={"Année": st.column_config.NumberColumn(format="%d", min_value=1, max_value=n)})

    st.divider()
    try:
        res = compute_all(projet)
        st.subheader("Synthèse du financement")
        fin_df = pd.DataFrame({
            "Capital": res["capital_annee"], "Comptes courants": res["cc_annee"],
            "Subventions": res["subventions_annee"], "Nouveaux emprunts": res["emprunt_nouveau"],
            "Remb. capital emprunt": -res["remboursement_capital_emprunt"],
            "Intérêts": -res["interets_emprunt"],
        }).T
        st.dataframe(fin_df.style.format("{:,.0f}"), use_container_width=True)
    except Exception as e:
        st.error(f"Erreur de calcul : {e}")

# ----------------------------------------------------------------------------
# PAGE : PERSONNEL
# ----------------------------------------------------------------------------
elif page == "👥 Charges de personnel":
    st.title("👥 Charges de personnel")
    st.caption("Ajoutez chaque poste avec son salaire brut mensuel et le taux de charges sociales applicable.")
    n = int(projet["info"]["duree_annees"])
    projet["personnel"] = st.data_editor(
        projet["personnel"], num_rows="dynamic", use_container_width=True, key="editor_pers",
        column_config={
            "Salaire brut mensuel": st.column_config.NumberColumn(format="%.2f"),
            "Charges sociales (%)": st.column_config.NumberColumn(format="%.1f"),
            "Mois travaillés Année 1": st.column_config.NumberColumn(format="%d", min_value=0, max_value=12),
            "Année d'entrée": st.column_config.NumberColumn(format="%d", min_value=1, max_value=n),
        },
    )
    st.divider()
    try:
        res = compute_all(projet)
        st.subheader("Charges de personnel totales (salaires + charges sociales)")
        st.dataframe(res["charges_personnel"].to_frame("Charges de personnel").T.style.format("{:,.0f}"),
                     use_container_width=True)
        fig = go.Figure(go.Bar(x=res["calendar_years"], y=res["charges_personnel"].values))
        fig.update_layout(title="Évolution des charges de personnel", height=350)
        st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.error(f"Erreur de calcul : {e}")

# ----------------------------------------------------------------------------
# PAGE : CHARGES FIXES & TAXES
# ----------------------------------------------------------------------------
elif page == "🧾 Charges fixes & taxes":
    st.title("🧾 Charges fixes et impôts & taxes")
    st.subheader("Charges externes / charges fixes")
    st.caption("Montant annuel HT en Année 1, avec un taux d'évolution annuelle appliqué les années suivantes.")
    projet["charges_fixes"] = st.data_editor(
        projet["charges_fixes"], num_rows="dynamic", use_container_width=True, key="editor_cf",
        column_config={
            "Montant annuel HT (Année 1)": st.column_config.NumberColumn(format="%.2f"),
            "Évolution annuelle (%)": st.column_config.NumberColumn(format="%.1f"),
        },
    )
    st.divider()
    st.subheader("Autres impôts & taxes (hors IS et TVA)")
    projet["autres_taxes"] = st.data_editor(
        projet["autres_taxes"], num_rows="dynamic", use_container_width=True, key="editor_taxes",
        column_config={"Montant annuel": st.column_config.NumberColumn(format="%.2f")},
    )
    st.divider()
    try:
        res = compute_all(projet)
        st.subheader("Total des charges fixes par année")
        st.dataframe(res["charges_fixes"].to_frame("Charges fixes").T.style.format("{:,.0f}"), use_container_width=True)
    except Exception as e:
        st.error(f"Erreur de calcul : {e}")

# ----------------------------------------------------------------------------
# PAGE : ETATS FINANCIERS
# ----------------------------------------------------------------------------
elif page == "📈 États financiers":
    st.title("📈 États financiers prévisionnels")
    try:
        res = compute_all(projet)
    except Exception as e:
        st.error(f"Impossible de calculer les états financiers : {e}")
        st.stop()

    devise = projet["info"]["devise"]
    fmt = "{:,.0f}"

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
        ["Compte de résultat", "Bilans", "Plan de financement", "BFR", "Trésorerie mensuelle", "Ratios"]
    )

    with tab1:
        st.dataframe(res["compte_resultat"].style.format(fmt), use_container_width=True, height=530)
        fig = go.Figure()
        fig.add_bar(x=res["calendar_years"], y=res["ca_total"].values, name="CA")
        fig.add_bar(x=res["calendar_years"], y=res["resultat_net"].values, name="Résultat net")
        fig.update_layout(barmode="group", height=380)
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        st.markdown("**Bilan de départ**")
        bd = res["bilan_depart"]
        c1, c2 = st.columns(2)
        c1.dataframe(pd.DataFrame({
            "Actif": ["Immo. incorporelles", "Immo. corporelles", "Immo. financières", "BFR initial", "TOTAL ACTIF"],
            devise: [bd["immo_incorporelles"], bd["immo_corporelles"], bd["immo_financieres"],
                     bd["bfr_initial"], bd["total_actif"]],
        }).style.format({devise: "{:,.0f}"}), use_container_width=True, hide_index=True)
        c2.dataframe(pd.DataFrame({
            "Passif": ["Capitaux propres", "Comptes courants", "Emprunts", "Subventions", "TOTAL PASSIF"],
            devise: [bd["capitaux_propres"], bd["comptes_courants"], bd["emprunts"],
                     bd["subventions"], bd["total_passif"]],
        }).style.format({devise: "{:,.0f}"}), use_container_width=True, hide_index=True)
        st.caption(f"Écart (excédent de trésorerie si positif, découvert si négatif) : **{money(bd['ecart_tresorerie'], devise)}**")
        st.markdown("**Bilans de fin d'exercice**")
        st.dataframe(res["bilans"].style.format(fmt), use_container_width=True, height=400)

    with tab3:
        st.markdown("**Besoins**")
        besoins = res["plan_financement_besoins"].copy()
        besoins.loc["TOTAL DES BESOINS"] = res["plan_financement_total_besoins"]
        st.dataframe(besoins.style.format(fmt), use_container_width=True)
        st.markdown("**Ressources**")
        ressources = res["plan_financement_ressources"].copy()
        ressources.loc["TOTAL DES RESSOURCES"] = res["plan_financement_total_ressources"]
        st.dataframe(ressources.style.format(fmt), use_container_width=True)
        ecarts = pd.DataFrame({"Écart annuel": res["plan_financement_ecart_annuel"],
                                "Trésorerie cumulée": res["plan_financement_ecart_cumule"]}).T
        st.dataframe(ecarts.style.format(fmt), use_container_width=True)

    with tab4:
        bfr_df = pd.DataFrame({"BFR": res["bfr"], "Variation": res["variation_bfr"]}).T
        st.dataframe(bfr_df.style.format(fmt), use_container_width=True)
        fig = go.Figure(go.Bar(x=res["calendar_years"], y=res["bfr"].values))
        fig.update_layout(title="Évolution du BFR", height=350)
        st.plotly_chart(fig, use_container_width=True)

    with tab5:
        tresorerie_m = res.get("tresorerie_mensuelle_annee1")
        if tresorerie_m is not None:
            st.caption("Hypothèse : encaissement le mois de facturation (décalages clients/fournisseurs déjà pris en compte annuellement via le BFR).")
            st.dataframe(tresorerie_m.style.format(fmt), use_container_width=True, height=470)
            fig = go.Figure(go.Scatter(x=list(tresorerie_m.index), y=tresorerie_m["Solde de trésorerie"].values,
                                        mode="lines+markers", fill="tozeroy"))
            fig.update_layout(title=f"Trésorerie — Année 1 ({res['calendar_years'][0]})", height=380)
            st.plotly_chart(fig, use_container_width=True)

    with tab6:
        ratios_disp = res["ratios"].copy()
        st.dataframe(ratios_disp.style.format("{:,.2f}"), use_container_width=True)
        st.caption(
            "Autonomie financière = capitaux propres / total du bilan. Capacité de remboursement = "
            "emprunts restant dus / CAF (nombre d'années de CAF nécessaires pour rembourser la dette). "
            "Seuil de rentabilité = chiffre d'affaires minimum pour couvrir l'ensemble des charges."
        )

# ----------------------------------------------------------------------------
# PAGE : RAPPORT PDF
# ----------------------------------------------------------------------------
elif page == "📄 Rapport complet (PDF)":
    st.title("📄 Générer le rapport complet")
    st.markdown(
        "Le rapport PDF reprend l'ensemble des états financiers calculés : synthèse, hypothèses, "
        "chiffre d'affaires, compte de résultat, investissements, plan de financement, bilans, BFR, "
        "trésorerie mensuelle et ratios clés."
    )
    try:
        res = compute_all(projet)
        st.success("✅ Les données du projet sont complètes, le rapport peut être généré.")
        col1, col2, col3 = st.columns(3)
        n = int(projet["info"]["duree_annees"])
        col1.metric("Chiffre d'affaires Année 1", money(res["ca_total"]["Année 1"], projet["info"]["devise"]))
        col2.metric(f"Résultat net Année {n}", money(res["resultat_net"][f"Année {n}"], projet["info"]["devise"]))
        col3.metric(f"Trésorerie fin Année {n}", money(res["tresorerie_fin_annee"][f"Année {n}"], projet["info"]["devise"]))

        if st.button("📄 Générer le rapport PDF", type="primary"):
            with st.spinner("Génération du rapport en cours..."):
                pdf_bytes = build_pdf_report(projet, res)
            st.session_state["pdf_bytes"] = pdf_bytes
            st.success("Rapport généré !")

        if "pdf_bytes" in st.session_state:
            nom_fichier = f"rapport_financier_{projet['info']['nom_projet'].replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.pdf"
            st.download_button("⬇️ Télécharger le rapport PDF", data=st.session_state["pdf_bytes"],
                                file_name=nom_fichier, mime="application/pdf", type="primary")
    except Exception as e:
        st.error(f"Impossible de générer le rapport : {e}")
        st.info("Vérifiez que toutes les sections (hypothèses, CA, investissements, financement...) sont bien complétées.")
