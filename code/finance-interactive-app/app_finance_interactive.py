# app_finance_interactive.py
# 🎓 Finance & Trésorerie – Cours avancé interactif (Streamlit)
# Monofichier, navigation par chapitres, graphiques interactifs et cas réels dynamiques
# -----------------------------------------------------------------------------------

import math
from dataclasses import dataclass
from typing import List, Dict

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ----------------------------- CONFIG ------------------------------------- #
st.set_page_config(
    page_title="Finance & Trésorerie – Cours interactif",
    page_icon="💼",
    layout="wide",
)

# ----------------------------- THEME / CSS -------------------------------- #
CUSTOM_CSS = """
<style>
:root { --primary:#12395b; --accent:#2a78c3; --muted:#f5f7fb; }
.block-container { padding-top: 1.25rem; }
.main > div { padding-top: 0 !important; }
h1,h2,h3 { color: var(--primary); }
.badge { display:inline-block; padding:.25rem .6rem; border-radius:999px; background:#eaf1f9; color:#184a78; font-weight:600; }
.kpi { background:linear-gradient(135deg,#ffffff 0%, #f6f9ff 100%); border:1px solid #eef2f7; border-radius:16px; padding:1rem 1.25rem; box-shadow:0 1px 10px rgba(16,24,40,.04); }
.card { background:#fff; border:1px solid #eef2f7; border-radius:16px; padding:1rem 1.25rem; }
.small { color:#6b7280; font-size:.9rem; }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ----------------------------- NAVIGATION --------------------------------- #
CHAPTERS = [
    "Introduction",
    "1) Trésorerie & innovations",
    "2) Valeur sociale & ESG",
    "3) Financement des PME",
    "4) CFO & IPO",
    "5) Liquidité & gestion",
    "6) Création de valeur",
    "7) Fonds de prêt (Private Debt)",
    "8) FinTech & modèle bancaire",
    "9) Évaluation & subjectivité",
    "10) Reverse factoring (ESP)",
    "11) Diversifier vs Concentrer",
    "📊 Synthèse & Dashboard",
]

with st.sidebar:
    st.image(
        "https://upload.wikimedia.org/wikipedia/commons/3/3f/Finance_analytics_icon.png",
        use_column_width=True,
    )
    st.markdown("### 💼 Finance & Trésorerie – Cours avancé")
    chapter = st.radio("Navigateur par chapitres", CHAPTERS, index=0)
    st.markdown("---")
    st.caption("Astuce: utilisez les contrôles pour tester des hypothèses et voir l'impact en temps réel.")

# ----------------------------- HELPERS ------------------------------------ #

def kpi(label:str, value:str, sublabel:str=""):
    with st.container():
        st.markdown(f"<div class='kpi'><div class='small'>{label}</div><h3 style='margin:.25rem 0'>{value}</h3><div class='small'>{sublabel}</div></div>", unsafe_allow_html=True)


def dcf_value(fcf0: float, growth: float, years: int, wacc: float, tv_growth: float) -> float:
    """Simple DCF with growing FCF and Gordon terminal value."""
    fcf_series = [(fcf0 * (1 + growth) ** t) for t in range(1, years + 1)]
    disc = [(1 + wacc) ** t for t in range(1, years + 1)]
    pv = sum(f / d for f, d in zip(fcf_series, disc))
    tv = fcf_series[-1] * (1 + tv_growth) / (wacc - tv_growth) if wacc > tv_growth else np.inf
    pv_tv = tv / ((1 + wacc) ** years)
    return pv + pv_tv


def dcf_heatmap(fcf0: float, years: int, waccs: List[float], growths: List[float], tv_growth: float) -> pd.DataFrame:
    data = []
    for g in growths:
        row = []
        for w in waccs:
            val = dcf_value(fcf0, g, years, w, tv_growth)
            row.append(val)
        data.append(row)
    df = pd.DataFrame(data, index=[f"g={int(g*100)}%" for g in growths], columns=[f"WACC={int(w*100)}%" for w in waccs])
    return df


def simulate_liquidity(initial_cash: float, dso: int, dpo: int, inventory_days: int, revenue: float, cogs_ratio: float) -> Dict[str, float]:
    """Approximate cash conversion metrics from simple working-capital days."""
    cogs = revenue * cogs_ratio
    ar = revenue * dso / 365
    ap = cogs * dpo / 365
    inv = (cogs / 365) * inventory_days
    wc = ar + inv - ap
    cash_needed = max(0.0, wc - initial_cash)
    return {"AR": ar, "AP": ap, "Inventory": inv, "WorkingCapital": wc, "CashGap": cash_needed}


def reverse_factoring_effect(dso: int, reduction_days: int, revenue: float) -> Dict[str, float]:
    """Cash released when DSO reduced via reverse factoring."""
    old_ar = revenue * dso / 365
    new_ar = revenue * max(0, dso - reduction_days) / 365
    released = old_ar - new_ar
    return {"Old_AR": old_ar, "New_AR": new_ar, "Cash_Released": released}

# ----------------------------- CONTENT ------------------------------------ #

if chapter == "Introduction":
    st.title("Finance & Trésorerie – Cours avancé interactif")
    st.markdown("""
    Bienvenue 👋 Ce cours explore **11 thèmes clés** de la finance d'entreprise moderne : trésorerie augmentée par la data, valeur sociale, fintech, IPO, liquidité, évaluation, reverse factoring, et la tension **diversification vs concentration**.

    **Comment utiliser ce cours ?**
    - Choisissez un chapitre dans la barre latérale.
    - Utilisez les **contrôles** (curseurs, sélecteurs) pour simuler des hypothèses.
    - Observez les **graphiques** et **indicateurs** se mettre à jour.
    - Ouvrez les **cas réels** dans les *expanders*.
    """)
    c1, c2, c3, c4 = st.columns(4)
    with c1: kpi("Chapitres", "11", "+ Synthèse")
    with c2: kpi("Outils", "DCF / Liquidity / RF", "Valo, BFR, Reverse factoring")
    with c3: kpi("Tech", "FinTech / Data / ESG", "Modèle bancaire & impact")
    with c4: kpi("Mode", "🔁 Interactif", "Simulations en direct")

# 1) Trésorerie & innovations
elif chapter == "1) Trésorerie & innovations":
    st.header("1) Trésorerie & innovations – du TMS 4.0 à la tokenisation")
    st.write("La trésorerie devient stratégique : prévisions pilotées par la data, paiements instantanés, visibilité temps réel.")

    col = st.columns([1,1])
    with col[0]:
        horizon = st.slider("Horizon de prévision (jours)", 7, 180, 60)
        vol = st.slider("Volatilité quotidienne estimée (σ %)", 0.0, 5.0, 1.2, 0.1)
        cash0 = st.number_input("Cash initial (€)", 0.0, 1e9, 5_000_000.0, 100_000.0)
    with col[1]:
        r_daily = st.slider("Rendement/jour moyen (%)", -0.2, 0.2, 0.02, 0.01)
        n_paths = st.slider("Scénarios Monte Carlo", 100, 5000, 1000, 100)

    # Monte Carlo cash projection
    rng = np.random.default_rng(0)
    shocks = rng.normal(r_daily/100, vol/100, size=(n_paths, horizon))
    paths = cash0 * (1 + shocks).cumprod(axis=1)

    p10, p50, p90 = np.percentile(paths, [10,50,90], axis=0)
    df_mc = pd.DataFrame({"Jour": np.arange(1, horizon+1), "P10": p10, "P50": p50, "P90": p90})
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df_mc["Jour"], y=df_mc["P50"], mode="lines", name="P50"))
    fig.add_trace(go.Scatter(x=df_mc["Jour"], y=df_mc["P10"], mode="lines", name="P10"))
    fig.add_trace(go.Scatter(x=df_mc["Jour"], y=df_mc["P90"], mode="lines", name="P90"))
    fig.update_layout(title="Projection probabiliste du cash (Monte Carlo)", yaxis_title="€", xaxis_title="Jour", height=420)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("💼 Cas réel – Paiements inter-entreprises accélérés"):
        st.markdown("**Grand industriel** : réduction du cycle de règlement (J+3 → H+12) via smart contracts. Impact : -45% de variabilité de cash intra-mensuelle, meilleure capacité d'investissement opportuniste.")

# 2) Valeur sociale & ESG
elif chapter == "2) Valeur sociale & ESG":
    st.header("2) Création de valeur sociale – de la performance à l'impact")
    st.write("Intégrer la **valeur sociale** et environnementale dans la finance : coût du capital, allocation, reporting.")

    c1, c2 = st.columns([1,1])
    with c1:
        esg_score = st.slider("Score ESG (0-100)", 0, 100, 70)
        wacc_base = st.slider("WACC de base (%)", 3.0, 15.0, 9.0, 0.1)
    with c2:
        esg_alpha = st.slider("Effet ESG sur WACC (bps/10 pts)", 0, 50, 20)
        revenue = st.number_input("Chiffre d'affaires (€)", 0.0, 1e12, 500_000_000.0, 1_000_000.0)

    wacc_adj = wacc_base/100 - (esg_score/10)*(esg_alpha/10_000)
    kpi("WACC ajusté (ESG)", f"{wacc_adj*100:.2f}%", "Hyp. linéaire simplifiée")

    # Illustration DCF impact ESG
    fcf0 = st.number_input("FCF année 1 (€)", 0.0, 1e12, 40_000_000.0, 1_000_000.0)
    g = st.slider("Croissance FCF (%)", 0.0, 12.0, 4.0, 0.1)
    years = st.slider("Période de projection (ans)", 3, 10, 5)
    g_term = st.slider("Croissance terminale (%)", 0.0, 4.0, 2.0, 0.1)

    valo_esg = dcf_value(fcf0, g/100, years, wacc_adj, g_term/100)
    kpi("Valeur d'entreprise (DCF)", f"€ {valo_esg:,.0f}", "Avec WACC ajusté ESG")

# 3) Financement des PME
elif chapter == "3) Financement des PME":
    st.header("3) Financement des PME – sortir des clivages")
    st.write("Mix bancaire, dette privée, plateformes, equity d'impact : vers un **écosystème hybride**.")

    mix = st.slider("Part du financement alternatif (%)", 0, 100, 35)
    cost_bank = st.slider("Coût moyen – dette bancaire (%)", 1.0, 12.0, 5.0, 0.1)
    cost_alt = st.slider("Coût moyen – financement alternatif (%)", 2.0, 18.0, 8.0, 0.1)

    wacc_mix = (1 - mix/100) * cost_bank + (mix/100) * cost_alt
    kpi("Coût moyen pondéré de la dette", f"{wacc_mix:.2f}%", "Mix bancaire/alternatif")

    df = pd.DataFrame({
        "Source": ["Bancaire","Alternatif"],
        "Poids": [100-mix, mix],
        "Coût": [cost_bank, cost_alt]
    })
    fig = px.bar(df, x="Source", y="Coût", color="Source", text="Coût")
    fig.update_layout(title="Comparatif de coût par source", yaxis_title="%", height=400, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("💼 Cas réel – Plateforme de prêts PME"):
        st.markdown("Plateforme européenne de **prêts participatifs** : >1 Md€ financés, défauts <2% sur portefeuilles régulés, accès rapide au capital de croissance.")

# 4) CFO & IPO
elif chapter == "4) CFO & IPO":
    st.header("4) Le CFO au cœur de l'IPO – valorisation, gouvernance et narration")
    st.write("Le CFO orchestre valorisation, conformité et **equity story**.")

    ev_sales = st.slider("Multiple EV/Ventes (x)", 0.5, 20.0, 6.0, 0.1)
    sales = st.number_input("Ventes N (€)", 0.0, 1e12, 300_000_000.0, 1_000_000.0)
    discount = st.slider("Décote d'IPO vs comparables (%)", 0.0, 40.0, 15.0, 1.0)

    ev = ev_sales * sales * (1 - discount/100)
    kpi("Valeur d'entreprise estimée", f"€ {ev:,.0f}", f"EV/Ventes={ev_sales}x, décote={discount}%")

    with st.expander("💼 Cas réel – IPO Tech européenne"):
        st.markdown("IPO Tech avec thèse de **souveraineté numérique** : valorisation tirée par croissance >20% et ARR récurrente.")

# 5) Liquidité & gestion
elif chapter == "5) Liquidité & gestion":
    st.header("5) L'insistance sur la liquidité – impacts 360°")
    st.write("La liquidité conditionne investissement, résilience et gouvernance du risque.")

    c1, c2, c3 = st.columns(3)
    with c1:
        cash = st.number_input("Cash initial (€)", 0.0, 1e12, 20_000_000.0, 100_000.0)
    with c2:
        dso = st.slider("DSO – Jours de crédit clients", 0, 180, 72)
        dpo = st.slider("DPO – Jours de crédit fournisseurs", 0, 180, 58)
    with c3:
        inv_days = st.slider("Jours d'inventaire", 0, 240, 45)
        revenue = st.number_input("Chiffre d'affaires (€)", 0.0, 1e12, 600_000_000.0, 1_000_000.0)
        cogs_ratio = st.slider("COGS / Ventes (%)", 10, 100, 62)

    sim = simulate_liquidity(cash, dso, dpo, inv_days, revenue, cogs_ratio/100)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("AR (clients)", f"€ {sim['AR']:,.0f}")
    c2.metric("AP (fournisseurs)", f"€ {sim['AP']:,.0f}")
    c3.metric("Inventaire", f"€ {sim['Inventory']:,.0f}")
    c4.metric("BFR", f"€ {sim['WorkingCapital']:,.0f}")

    df_wc = pd.DataFrame({"Poste":["AR","AP","Inventory"], "€":[sim['AR'], -sim['AP'], sim['Inventory']]} )
    fig = px.bar(df_wc, x="Poste", y="€", color="Poste", text="€")
    fig.update_layout(title="Structure de BFR (approx.)", height=400, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

# 6) Création de valeur
elif chapter == "6) Création de valeur":
    st.header("6) Création de valeur – économique, comptable, boursière, perçue")
    st.write("Comparer **DCF** vs **valeur de marché** vs **valeur perçue**.")

    fcf0 = st.number_input("FCF année 1 (€)", 0.0, 1e12, 50_000_000.0, 1_000_000.0)
    g = st.slider("Croissance FCF (%)", 0.0, 15.0, 5.0, 0.1)
    years = st.slider("Horizon (ans)", 3, 10, 5)
    wacc = st.slider("WACC (%)", 3.0, 15.0, 9.0, 0.1)
    g_term = st.slider("Croissance terminale (%)", 0.0, 4.0, 2.0, 0.1)

    valo = dcf_value(fcf0, g/100, years, wacc/100, g_term/100)
    market = st.number_input("Capitalisation boursière (proxy, €)", 0.0, 1e13, 3_200_000_000.0, 1_000_000.0)
    kpi("Valeur DCF", f"€ {valo:,.0f}")
    kpi("Valeur de marché", f"€ {market:,.0f}")

    df = pd.DataFrame({"Type":["DCF","Marché"], "Valeur":[valo, market]})
    fig = px.bar(df, x="Type", y="Valeur", text="Valeur", color="Type")
    fig.update_layout(title="Écart de valorisation", showlegend=False, height=380)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("🧪 Sensibilité (WACC vs croissance)"):
        w_grid = [x/100 for x in range(5, 17, 1)]
        g_grid = [x/100 for x in range(0, 11, 1)]
        df_hm = dcf_heatmap(fcf0, years, w_grid, g_grid, g_term/100)
        fig_hm = px.imshow(df_hm, aspect="auto", text_auto=False, title="Sensibilité DCF (WACC vs g)")
        st.plotly_chart(fig_hm, use_container_width=True)

# 7) Fonds de prêt
elif chapter == "7) Fonds de prêt (Private Debt)":
    st.header("7) Émergence des fonds de prêt à l'économie (Private Debt)")
    st.write("Dette directe aux entreprises, cohabitation avec le crédit bancaire.")

    aum = st.slider("Taille du marché (Md$)", 200, 3000, 1600, 50)
    growth = st.slider("Croissance annuelle (%)", 0.0, 25.0, 12.0, 0.5)
    years = st.slider("Projection (ans)", 1, 10, 5)

    series = [aum * ((1 + growth/100) ** t) for t in range(0, years+1)]
    df = pd.DataFrame({"Année": list(range(0, years+1)), "AUM (Md$)": series})
    fig = px.line(df, x="Année", y="AUM (Md$)")
    fig.update_layout(title="Projection de la dette privée (AUM)", height=380)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("💼 Cas réel – Fonds mid-cap"):
        st.markdown("Fonds européens finançant ETI/PME de croissance : structuration flexible, covenants sur mesure, cohabitation avec banques chefs de file.")

# 8) FinTech
elif chapter == "8) FinTech & modèle bancaire":
    st.header("8) FinTech – paiements, plateformes et désintermédiation")
    st.write("Paiements instantanés, KYC digital, scoring alternatif : mutation du P&L bancaire.")

    seg = st.multiselect("Segments FinTech", ["Paiements","Crédit","Investissement","Assurance","Infra"], default=["Paiements","Crédit"]) 
    base = {"Paiements": 100, "Crédit": 70, "Investissement": 40, "Assurance": 30, "Infra": 20}
    gain = st.slider("Gains d'efficience vs banques (%)", 0, 90, 35)

    df = pd.DataFrame({"Segment": seg, "Volume index": [base[s] for s in seg]})
    df["Après-désintermédiation"] = df["Volume index"] * (1 + gain/100)
    fig = px.bar(df, x="Segment", y=["Volume index","Après-désintermédiation"], barmode="group")
    fig.update_layout(title="Pression concurrentielle FinTech", height=380)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("💼 Cas réels – Paiements & transferts"):
        st.markdown("**Transferts transfrontaliers** : réduction des frais jusqu'à -90% grâce aux plateformes et aux taux mid-market, intégration API dans l'e-commerce.")

# 9) Évaluation & subjectivité
elif chapter == "9) Évaluation & subjectivité":
    st.header("9) Évaluation : une subjectivité à encadrer")
    st.write("WACC, croissance terminale, comparables : sources d'ambiguïté et de biais.")

    fcf0 = st.number_input("FCF année 1 (€)", 0.0, 1e12, 30_000_000.0, 1_000_000.0)
    g = st.slider("Croissance FCF (%)", 0.0, 12.0, 4.0, 0.1)
    years = st.slider("Horizon (ans)", 3, 10, 5)
    wacc_low = st.slider("WACC bas (%)", 3.0, 12.0, 7.0, 0.1)
    wacc_high = st.slider("WACC haut (%)", 4.0, 20.0, 12.0, 0.1)
    g_term = st.slider("g terminale (%)", 0.0, 4.0, 2.0, 0.1)

    valo_low = dcf_value(fcf0, g/100, years, wacc_low/100, g_term/100)
    valo_high = dcf_value(fcf0, g/100, years, wacc_high/100, g_term/100)
    df = pd.DataFrame({"Scénario":["WACC bas","WACC haut"], "Valeur":[valo_low, valo_high]})
    fig = px.bar(df, x="Scénario", y="Valeur", text="Valeur", color="Scénario")
    fig.update_layout(title="Fourchette de valorisation (sensibilité WACC)", height=380, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("🧭 Bonnes pratiques"):
        st.markdown("""
        - Documenter les hypothèses (WACC, g, comparables)
        - Trianguler DCF / comparables / transactions
        - Ajouter des **analyses de sensibilité** et **scénarios**
        - Séparer effets *business* vs *marché* (taux, prime de risque)
        """)

# 10) Reverse factoring
elif chapter == "10) Reverse factoring (ESP)":
    st.header("10) Reverse factoring – l'exemple espagnol")
    st.write("Accélération des encaissements fournisseurs via validation client → paiement anticipé par une banque/plateforme.")

    dso = st.slider("DSO initial (jours)", 0, 180, 78)
    cut = st.slider("Réduction de DSO (jours)", 0, 60, 28)
    revenue = st.number_input("Ventes annuelles (€)", 0.0, 1e12, 250_000_000.0, 1_000_000.0)
    res = reverse_factoring_effect(dso, cut, revenue)

    c1, c2, c3 = st.columns(3)
    c1.metric("AR avant", f"€ {res['Old_AR']:,.0f}")
    c2.metric("AR après", f"€ {res['New_AR']:,.0f}")
    c3.metric("Cash libéré", f"€ {res['Cash_Released']:,.0f}")

    df = pd.DataFrame({"État":["Avant","Après"], "AR":[res['Old_AR'], res['New_AR']]})
    fig = px.bar(df, x="État", y="AR", text="AR", color="État")
    fig.update_layout(title="Effet sur les comptes clients (AR)", height=360, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("💼 Cas réel – Programme national"):
        st.markdown("Programme bancaire à grande échelle : DSO moyen passé de ~78 j à ~32 j sur un panel de PME, tension de trésorerie fortement réduite.")

# 11) Diversifier vs Concentrer
elif chapter == "11) Diversifier vs Concentrer":
    st.header("11) Diversifier vs Concentrer – prudence et courage")
    st.write("La diversification réduit le risque idiosyncratique mais peut diluer l'alpha. La concentration suppose connaissance profonde et discipline de risque.")

    n = st.slider("Nombre de lignes (diversification)", 1, 80, 15)
    sigma_idio = st.slider("Volatilité idiosyncratique par ligne (%)", 5.0, 40.0, 20.0, 0.5)
    corr = st.slider("Corrélation moyenne", 0.0, 1.0, 0.25, 0.01)

    # Portfolio variance approx: var = (1/n)*s2 + (1-1/n)*rho*s2
    s2 = (sigma_idio/100)**2
    var_p = (1/n)*s2 + (1 - 1/n)*corr*s2
    sigma_p = math.sqrt(var_p)
    kpi("Volatilité portefeuille (approx)", f"{sigma_p*100:.2f}%", f"n={n}, ρ={corr}")

    xs = np.arange(1, 81)
    sigmas = [math.sqrt((1/x)*s2 + (1 - 1/x)*corr*s2)*100 for x in xs]
    df = pd.DataFrame({"Lignes": xs, "Volatilité %": sigmas})
    fig = px.line(df, x="Lignes", y="Volatilité %")
    fig.update_layout(title="Effet de la diversification sur la volatilité", height=380)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("🧭 Guide pratique"):
        st.markdown("""
        - Concentrer sur **avantages informationnels** prouvés
        - Limites de position et *stop-loss* disciplinés
        - Mesurer la **corrélation** réelle (en régime de stress)
        - Diversifier **les sources de risque**, pas seulement le nombre de lignes
        """)

# Synthèse & Dashboard
elif chapter == "📊 Synthèse & Dashboard":
    st.header("📊 Synthèse – Tableau de bord")
    st.write("Ajustez des paramètres globaux pour une vue d'ensemble condensée.")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        wacc = st.slider("WACC global (%)", 3.0, 15.0, 9.0, 0.1)
    with c2:
        g = st.slider("Croissance FCF (%)", 0.0, 12.0, 4.0, 0.1)
    with c3:
        esg = st.slider("Score ESG", 0, 100, 70)
    with c4:
        dso = st.slider("DSO (jours)", 0, 180, 60)

    fcf0 = 40_000_000
    valo = dcf_value(fcf0, g/100, 5, wacc/100, 0.02)
    esg_adj = wacc/100 - (esg/10)*(0.002)  # bps fictifs
    valo_esg = dcf_value(fcf0, g/100, 5, max(esg_adj, 0.01), 0.02)
    rf = reverse_factoring_effect(dso, 20, 500_000_000)

    c1, c2, c3 = st.columns(3)
    c1.metric("Valeur DCF (base)", f"€ {valo:,.0f}")
    c2.metric("Valeur DCF (ESG adj)", f"€ {valo_esg:,.0f}")
    c3.metric("Cash libéré (RF)", f"€ {rf['Cash_Released']:,.0f}")

    df = pd.DataFrame({"Indicateur":["DCF base","DCF ESG","Cash libéré"], "Valeur":[valo, valo_esg, rf['Cash_Released']]})
    fig = px.bar(df, x="Indicateur", y="Valeur", text="Valeur", color="Indicateur")
    fig.update_layout(title="Vue synthétique des leviers", height=380, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    st.info("Export : utilisez le menu ⋮ de chaque graphique pour télécharger les images/CSV.")

# ----------------------------- FOOTER ------------------------------------- #
st.caption("© 2025 – Cours interactif de finance d'entreprise | Streamlit + Plotly | Version monofichier")
