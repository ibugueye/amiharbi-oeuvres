"""
DataCG — prototype fonctionnel
Plateforme combinant formation en ligne (contenu du livre) et ateliers analytiques
interactifs (les 4 ateliers du livre, exécutés en direct sur des données réelles
ou importées par l'utilisateur).

Prototype de démonstration : l'authentification, les cohortes et la progression
sont simulées en mémoire de session (pas de base de données persistante).
"""
import json
import io
import re as _re
from pathlib import Path

import pandas as pd
import streamlit as st

from pipelines import ATELIERS, ColonnesManquantes

APP_DIR = Path(__file__).parent
DATA_DIR = APP_DIR / "data"

st.set_page_config(page_title="DataCG", page_icon="🌱", layout="wide", initial_sidebar_state="expanded")

# ----------------------------------------------------------------------------
# Style — reprend la palette du document d'architecture (indigo + or, IBM Plex)
# ----------------------------------------------------------------------------
st.markdown("""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Newsreader:wght@500;600&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@500&display=swap" rel="stylesheet">
<style>
  :root {
    --ink: #141a24; --ink-soft: #454e5c; --ink-faint: #7b8493;
    --accent: #223a63; --accent-soft: #3d5687; --accent-tint: #e7ebf3;
    --gold: #a8762c; --gold-tint: #f3e9d7;
    --good: #3f7d5c; --good-tint: #e3efe8;
    --line: #dbdfe6;
  }
  html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; color: var(--ink); }
  h1, h2, h3 { font-family: 'Newsreader', serif !important; }
  .stApp { background: #f6f7f9; }
  section[data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid var(--line); }
  .dcg-brand { font-family: 'Newsreader', serif; font-weight: 600; font-size: 1.5rem; color: var(--accent); margin-bottom: 0; }
  .dcg-brand .tag { font-family: 'IBM Plex Mono', monospace; font-size: 0.7rem; color: var(--ink-faint); display:block; letter-spacing: 0.06em; }
  .dcg-card {
    background: white; border: 1px solid var(--line); border-radius: 10px;
    padding: 1.1rem 1.3rem; margin-bottom: 0.9rem;
  }
  .dcg-eyebrow {
    font-family: 'IBM Plex Mono', monospace; font-size: 0.68rem; letter-spacing: 0.08em;
    text-transform: uppercase; color: var(--gold); font-weight: 600;
  }
  .dcg-pill {
    display: inline-block; padding: 0.15rem 0.6rem; border-radius: 999px;
    font-family: 'IBM Plex Mono', monospace; font-size: 0.68rem; font-weight: 500;
    background: var(--accent-tint); color: var(--accent-soft); margin-right: 0.3rem;
  }
  .dcg-pill.done { background: var(--good-tint); color: var(--good); }
  .dcg-narration {
    background: var(--gold-tint); border-left: 3px solid var(--gold); border-radius: 6px;
    padding: 0.9rem 1.1rem; font-size: 0.95rem; margin: 0.8rem 0 1.2rem;
  }
  div[data-testid="stMetric"] {
    background: white; border: 1px solid var(--line); border-radius: 10px; padding: 0.8rem 1rem;
  }
</style>
""", unsafe_allow_html=True)

# ----------------------------------------------------------------------------
# Données de contenu (pédagogique + cohorte simulée)
# ----------------------------------------------------------------------------
@st.cache_data
def charger_cours():
    with open(DATA_DIR / "course_content.json", encoding="utf-8") as f:
        return json.load(f)

@st.cache_data
def charger_jeu_defaut(nom_fichier):
    return pd.read_csv(DATA_DIR / nom_fichier)

COURS = charger_cours()
TOTAL_CHAPITRES = sum(len(p["chapitres"]) for p in COURS)

COHORTE_DEMO = pd.DataFrame([
    {"Étudiant": "Aminata Diop", "Modules terminés": 5, "Ateliers réalisés": 3, "Dernière activité": "Il y a 2 jours"},
    {"Étudiant": "Cheikh Ndiaye", "Modules terminés": 6, "Ateliers réalisés": 4, "Dernière activité": "Aujourd'hui"},
    {"Étudiant": "Fatou Sarr", "Modules terminés": 2, "Ateliers réalisés": 1, "Dernière activité": "Il y a 6 jours"},
    {"Étudiant": "Ibrahima Ba", "Modules terminés": 6, "Ateliers réalisés": 2, "Dernière activité": "Il y a 1 jour"},
    {"Étudiant": "Khadija Sy", "Modules terminés": 4, "Ateliers réalisés": 4, "Dernière activité": "Aujourd'hui"},
    {"Étudiant": "Moustapha Diallo", "Modules terminés": 1, "Ateliers réalisés": 0, "Dernière activité": "Il y a 12 jours"},
    {"Étudiant": "Ndeye Faye", "Modules terminés": 6, "Ateliers réalisés": 4, "Dernière activité": "Hier"},
    {"Étudiant": "Ousmane Sow", "Modules terminés": 3, "Ateliers réalisés": 2, "Dernière activité": "Il y a 3 jours"},
])

# ----------------------------------------------------------------------------
# État de session (simule un compte + une progression)
# ----------------------------------------------------------------------------
def init_state():
    ss = st.session_state
    ss.setdefault("role", "Étudiant")
    ss.setdefault("nav_radio", "Accueil")
    ss.setdefault("chapitres_termines", {"Chapitre 1 — Introduction : pourquoi la data science pour les entreprises et professionnels sénégalais",
                                          "Chapitre 2 — Qu'est-ce que la Data Science ? Définitions, disciplines connexes",
                                          "Chapitre 3 — Le contrôle de gestion à l'ère de la donnée"})
    ss.setdefault("ateliers_termines", set())
    ss.setdefault("atelier_actif", None)
    ss.setdefault("dernier_resultat", {})

init_state()

# Une navigation déclenchée par un bouton ailleurs dans la page (ex. "Continuer
# la formation") doit être appliquée AVANT que le widget radio ne soit instancié
# dans la barre latérale : Streamlit interdit de modifier st.session_state[key]
# une fois le widget `key` déjà rendu dans le run courant.
if st.session_state.get("_nav_pending"):
    st.session_state["nav_radio"] = st.session_state.pop("_nav_pending")

def naviguer_vers(page_cible):
    st.session_state["_nav_pending"] = page_cible
    st.rerun()

# ----------------------------------------------------------------------------
# Barre latérale — identité + navigation
# ----------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<p class="dcg-brand">DataCG<span class="tag">prototype fonctionnel</span></p>', unsafe_allow_html=True)
    st.caption("Formation + ateliers analytiques, à partir de *Data Science & Contrôle de Gestion*.")
    st.divider()

    role = st.selectbox("Se connecter en tant que", ["Étudiant", "Formateur"], index=0 if st.session_state.role == "Étudiant" else 1)
    st.session_state.role = role
    if role == "Étudiant":
        st.markdown("**Aminata Diop**  \nÉtudiante — Master Contrôle de Gestion")
    else:
        st.markdown("**Dr. Moussa Fall**  \nFormateur — cohorte *CG2 — 2026*")

    st.divider()
    pages_etudiant = ["Accueil", "Formation", "Ateliers", "Ma progression"]
    pages_formateur = ["Accueil", "Formation", "Ateliers", "Mes cohortes"]
    options = pages_etudiant if role == "Étudiant" else pages_formateur
    if st.session_state.nav_radio not in options:
        st.session_state.nav_radio = "Accueil"
    st.radio("Navigation", options, key="nav_radio", label_visibility="collapsed")

    st.divider()
    st.caption("Prototype de démonstration — authentification, cohortes et progression simulées en session (pas de base de données).")

# L'atelier actif (le cas échéant) prend le pas sur la navigation standard.
page = "Atelier" if st.session_state.atelier_actif else st.session_state.nav_radio

# ----------------------------------------------------------------------------
# Page : Accueil
# ----------------------------------------------------------------------------
if page == "Accueil":
    nb_termines = len(st.session_state.chapitres_termines)
    nb_ateliers = len(st.session_state.ateliers_termines)
    if st.session_state.role == "Étudiant":
        st.title("Bonjour Aminata 👋")
        st.caption("Voici où vous en êtes dans votre parcours DataCG.")
        c1, c2, c3 = st.columns(3)
        c1.metric("Chapitres terminés", f"{nb_termines} / {TOTAL_CHAPITRES}")
        c2.metric("Ateliers réalisés", f"{nb_ateliers} / 4")
        c3.metric("Progression globale", f"{round((nb_termines/TOTAL_CHAPITRES*0.6 + nb_ateliers/4*0.4)*100)}%")
        st.progress((nb_termines/TOTAL_CHAPITRES*0.6 + nb_ateliers/4*0.4))

        st.markdown("### Reprendre où vous en étiez")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown('<div class="dcg-card"><span class="dcg-eyebrow">Formation</span><h4>Partie II — Le processus de la data science en entreprise</h4><p>Prochain chapitre à voir : Chapitre 6 — Cadrage et compréhension du besoin métier.</p></div>', unsafe_allow_html=True)
            if st.button("Continuer la formation →", use_container_width=True):
                naviguer_vers("Formation")
        with col2:
            st.markdown('<div class="dcg-card"><span class="dcg-eyebrow">Atelier suggéré</span><h4>Atelier 1 — Prévision des ventes</h4><p>Reprenez le pipeline de régression sur les données Teranga Distribution, ou importez les vôtres.</p></div>', unsafe_allow_html=True)
            if st.button("Ouvrir l'atelier →", use_container_width=True):
                st.session_state.atelier_actif = "ventes"; st.rerun()
    else:
        st.title("Bonjour Dr. Fall 👋")
        st.caption("Vue d'ensemble de la cohorte CG2 — 2026 (données de démonstration).")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Étudiants inscrits", len(COHORTE_DEMO))
        c2.metric("Progression moyenne", f"{round(COHORTE_DEMO['Modules terminés'].mean()/6*100)}%")
        c3.metric("Ateliers exécutés (total)", int(COHORTE_DEMO["Ateliers réalisés"].sum()))
        c4.metric("Étudiants à relancer", int((COHORTE_DEMO["Modules terminés"] <= 2).sum()))
        st.markdown("### Étudiants nécessitant un suivi")
        a_relancer = COHORTE_DEMO[COHORTE_DEMO["Modules terminés"] <= 2]
        st.dataframe(a_relancer, hide_index=True, use_container_width=True)
        if st.button("Voir toute la cohorte →"):
            naviguer_vers("Mes cohortes")

# ----------------------------------------------------------------------------
# Page : Formation
# ----------------------------------------------------------------------------
elif page == "Formation":
    st.title("Formation")
    st.caption(f"{len(COURS)} parties · {TOTAL_CHAPITRES} chapitres — contenu de l'ouvrage *Data Science & Contrôle de Gestion*.")

    for partie in COURS:
        n_ok = sum(1 for c in partie["chapitres"] if c["titre"] in st.session_state.chapitres_termines)
        with st.expander(f"**{partie['partie']}** — {partie['sous_titre']}  ·  {n_ok}/{len(partie['chapitres'])} terminés"):
            for chap in partie["chapitres"]:
                termine = chap["titre"] in st.session_state.chapitres_termines
                cols = st.columns([0.06, 0.94])
                with cols[0]:
                    coche = st.checkbox("", value=termine, key=f"chk_{chap['titre']}", label_visibility="collapsed")
                with cols[1]:
                    with st.popover(chap["titre"], use_container_width=True):
                        st.write(chap["extrait"] + " …")
                if coche and not termine:
                    st.session_state.chapitres_termines.add(chap["titre"])
                elif not coche and termine:
                    st.session_state.chapitres_termines.discard(chap["titre"])

# ----------------------------------------------------------------------------
# Page : Ateliers (galerie)
# ----------------------------------------------------------------------------
elif page == "Ateliers":
    st.title("Ateliers pratiques")
    st.caption("Quatre cas d'usage du livre, exécutés en direct sur un jeu de données pédagogique ou sur vos propres données.")
    cols = st.columns(2)
    for i, (key, mod) in enumerate(ATELIERS.items()):
        with cols[i % 2]:
            fait = "✅ Réalisé" if key in st.session_state.ateliers_termines else "Non commencé"
            st.markdown(f"""
            <div class="dcg-card">
              <span class="dcg-eyebrow">{mod.SOUS_TITRE}</span>
              <h3 style="margin:0.3rem 0;">{mod.TITRE}</h3>
              <p style="color:var(--ink-soft); font-size:0.92rem;">{mod.DESCRIPTION}</p>
              <span class="dcg-pill {'done' if key in st.session_state.ateliers_termines else ''}">{fait}</span>
            </div>
            """, unsafe_allow_html=True)
            if st.button(f"Lancer « {mod.TITRE} » →", key=f"open_{key}", use_container_width=True):
                st.session_state.atelier_actif = key
                st.rerun()

# ----------------------------------------------------------------------------
# Page : Atelier (exécution)
# ----------------------------------------------------------------------------
elif page == "Atelier":
    key = st.session_state.atelier_actif
    mod = ATELIERS[key]
    if st.button("← Retour aux ateliers"):
        st.session_state.atelier_actif = None
        naviguer_vers("Ateliers")

    st.title(mod.TITRE)
    st.caption(mod.SOUS_TITRE + " — " + mod.DESCRIPTION)

    st.markdown("#### 1. Choisir les données")
    source = st.radio("Source des données", ["Jeu de données pédagogique", "Importer mon propre fichier CSV"], horizontal=True, key=f"src_{key}")

    df = None
    if source == "Jeu de données pédagogique":
        df = charger_jeu_defaut(mod.FICHIER_DEFAUT)
        st.caption(f"Jeu de données : `{mod.FICHIER_DEFAUT}` — {len(df)} lignes, {len(df.columns)} colonnes.")
    else:
        st.caption("Colonnes attendues : " + ", ".join(f"`{c}`" for c in mod.COLONNES_REQUISES))
        fichier = st.file_uploader("Fichier CSV", type=["csv"], key=f"upload_{key}")
        if fichier is not None:
            try:
                df = pd.read_csv(fichier)
            except Exception as e:
                st.error(f"Impossible de lire ce fichier : {e}")

    if df is not None:
        with st.expander("Aperçu des données importées"):
            st.dataframe(df.head(20), use_container_width=True)

        st.markdown("#### 2. Lancer l'analyse")
        if st.button("▶ Lancer l'analyse", type="primary", key=f"run_{key}"):
            with st.spinner("Nettoyage, exploration et modélisation en cours…"):
                try:
                    resultat = mod.run(df)
                    st.session_state.dernier_resultat[key] = resultat
                    st.session_state.ateliers_termines.add(key)
                except ColonnesManquantes as e:
                    st.session_state.dernier_resultat[key] = {"erreur": str(e)}

    resultat = st.session_state.dernier_resultat.get(key)
    if resultat and "erreur" in resultat:
        st.error(
            f"**Le fichier importé ne correspond pas au schéma attendu par cet atelier.**\n\n{resultat['erreur']}\n\n"
            "Vérifiez les noms de colonnes ci-dessus, ou utilisez le jeu de données pédagogique pour voir l'atelier fonctionner."
        )
    elif resultat:
        st.markdown("#### 3. Résultats")
        narration_html = resultat["narration"]
        narration_html = _re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", narration_html)
        st.markdown(f'<div class="dcg-narration">{narration_html}</div>', unsafe_allow_html=True)

        st.dataframe(resultat["metrics"], hide_index=True, use_container_width=True)

        fig_cols = st.columns(len(resultat["figures"]))
        for c, (titre_fig, fig) in zip(fig_cols, resultat["figures"]):
            with c:
                st.pyplot(fig, use_container_width=True)
                st.caption(titre_fig)

        with st.expander("Tableau de synthèse détaillé"):
            st.dataframe(resultat["table_regions"], use_container_width=True)

        rapport = io.StringIO()
        rapport.write(f"Rapport — {mod.TITRE}\n")
        rapport.write(f"{'=' * 50}\n\n")
        rapport.write(resultat["narration"].replace("**", "") + "\n\n")
        rapport.write(resultat["metrics"].to_string(index=False))
        st.download_button("⬇ Télécharger le rapport (texte)", rapport.getvalue(),
                            file_name=f"rapport_{key}.txt", mime="text/plain")

# ----------------------------------------------------------------------------
# Page : Ma progression (étudiant)
# ----------------------------------------------------------------------------
elif page == "Ma progression":
    st.title("Ma progression")
    nb_termines = len(st.session_state.chapitres_termines)
    nb_ateliers = len(st.session_state.ateliers_termines)
    c1, c2 = st.columns(2)
    c1.metric("Chapitres terminés", f"{nb_termines} / {TOTAL_CHAPITRES}")
    c2.metric("Ateliers réalisés", f"{nb_ateliers} / 4")

    st.markdown("### Par module")
    for partie in COURS:
        n_ok = sum(1 for c in partie["chapitres"] if c["titre"] in st.session_state.chapitres_termines)
        st.write(f"**{partie['partie']}** — {partie['sous_titre']}")
        st.progress(n_ok / len(partie["chapitres"]))

    st.markdown("### Ateliers")
    for key, mod in ATELIERS.items():
        fait = key in st.session_state.ateliers_termines
        st.write(("✅ " if fait else "⬜ ") + mod.TITRE)

    if nb_termines == TOTAL_CHAPITRES and nb_ateliers == 4:
        st.success("Parcours complet ! Un certificat serait généré ici dans la version complète.")

# ----------------------------------------------------------------------------
# Page : Mes cohortes (formateur)
# ----------------------------------------------------------------------------
elif page == "Mes cohortes":
    st.title("Mes cohortes")
    st.caption("Cohorte *CG2 — 2026* — 8 étudiants inscrits. Données de démonstration.")

    c1, c2, c3 = st.columns(3)
    c1.metric("Progression moyenne (modules)", f"{COHORTE_DEMO['Modules terminés'].mean():.1f} / 6")
    c2.metric("Ateliers réalisés (moyenne)", f"{COHORTE_DEMO['Ateliers réalisés'].mean():.1f} / 4")
    c3.metric("Inactifs (+ 5 jours)", int(COHORTE_DEMO["Dernière activité"].str.contains("jours").sum()))

    st.markdown("### Détail par étudiant")
    st.dataframe(
        COHORTE_DEMO.assign(**{"Progression": (COHORTE_DEMO["Modules terminés"] / 6 * 100).round(0).astype(int).astype(str) + "%"}),
        hide_index=True, use_container_width=True,
    )

    st.markdown("### Déposer un jeu de données pour un cas pratique de cohorte")
    st.file_uploader("Fichier CSV (visible uniquement par cette cohorte — prototype : non persisté)", type=["csv"], key="upload_formateur")
