
import streamlit as st
import pandas as pd

st.title("Simulation Décisionnelle AMIHARBI")

df = pd.read_csv("datasets/finance_dataset.csv")

revenu_base = df["revenus"].mean()
cout_base = df["couts"].mean()

st.subheader("Paramètres de simulation")

revenu_sim = st.slider(
    "Variation des revenus (%)",
    min_value=-50,
    max_value=50,
    value=0
)

cout_sim = st.slider(
    "Variation des coûts (%)",
    min_value=-50,
    max_value=50,
    value=0
)

revenus = revenu_base * (1 + revenu_sim/100)
couts = cout_base * (1 + cout_sim/100)

profit = revenus - couts
rentabilite = profit / revenus
risque = couts / revenus
efficacite = profit / couts

score = (rentabilite + efficacite + (1-risque)) / 3

st.subheader("Résultats simulés")

col1, col2 = st.columns(2)

col1.metric("Revenus simulés", round(revenus,2))
col1.metric("Profit simulé", round(profit,2))

col2.metric("Coûts simulés", round(couts,2))
col2.metric("Score AMIHARBI", round(score,2))

st.subheader("Interprétation")

if score < 0.3:
    st.warning("⚠ Score faible — Risque stratégique élevé.")
elif score < 0.6:
    st.info("ℹ Performance moyenne — Optimisation recommandée.")
else:
    st.success("✅ Bonne performance stratégique.")
