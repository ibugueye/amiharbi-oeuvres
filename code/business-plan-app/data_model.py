"""
Modèle de données par défaut pour l'application de Business Plan.
Toutes les données du projet vivent dans st.session_state["projet"].
"""
import pandas as pd

MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
        "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]

CATEGORIES_INVEST = ["Corporel", "Incorporel", "Financier"]


def default_projet():
    """Retourne la structure de données par défaut d'un nouveau projet."""
    return {
        "info": {
            "nom_projet": "Mon Nouveau Projet",
            "porteur": "",
            "secteur": "",
            "duree_annees": 3,
            "devise": "€",
            "annee_1": 2026,
            "soumis_is": True,
            "taux_is": [15.0, 25.0, 25.0],
            "assujetti_tva": True,
            "taux_tva": 20.0,
            "tresorerie_initiale": 0.0,
        },

        # Chiffre d'affaires : une ligne par produit/service
        "produits": pd.DataFrame([
            {"Produit / Service": "Produit / Service A", "Prix de vente unitaire HT": 100.0,
             "Coût d'achat / revient unitaire HT": 40.0,
             "Crédit client (jours)": 30, "Crédit fournisseur (jours)": 30,
             "Délai de stockage (jours)": 0},
        ]),

        # CA annuel prévisionnel par produit et par année (colonnes ajoutées dynamiquement)
        "ca_annuel": pd.DataFrame({
            "Produit / Service": ["Produit / Service A"],
            "Année 1": [50000.0],
            "Année 2": [80000.0],
            "Année 3": [100000.0],
        }),

        # Répartition mensuelle du CA Année 1 (en % du total annuel par produit)
        "ca_mensuel_pct": pd.DataFrame(
            [[100 / 12] * 12],
            columns=MOIS,
            index=["Produit / Service A"],
        ),

        # Investissements
        "investissements": pd.DataFrame([
            {"Désignation": "Matériel informatique", "Catégorie": "Corporel",
             "Montant HT": 5000.0, "Année d'acquisition": 1, "Durée d'amortissement (années)": 3},
        ]),

        # Financement
        "capital": pd.DataFrame([
            {"Apporteur": "Associé 1", "Montant": 10000.0, "Année": 1},
        ]),
        "comptes_courants": pd.DataFrame([
            {"Associé": "Associé 1", "Montant": 0.0, "Année": 1},
        ]),
        "subventions": pd.DataFrame([
            {"Libellé": "", "Montant": 0.0, "Année": 1},
        ]),
        "emprunts": pd.DataFrame([
            {"Libellé": "Emprunt bancaire", "Montant": 0.0, "Taux annuel (%)": 3.0,
             "Durée (années)": 5, "Année de départ": 1},
        ]),

        # Personnel
        "personnel": pd.DataFrame([
            {"Poste": "Dirigeant", "Salaire brut mensuel": 2500.0,
             "Charges sociales (%)": 45.0, "Mois travaillés Année 1": 12,
             "Année d'entrée": 1},
        ]),

        # Charges fixes / charges externes (montant annuel HT, année 1 de référence)
        "charges_fixes": pd.DataFrame([
            {"Poste": "Loyer", "Montant annuel HT (Année 1)": 6000.0,
             "Évolution annuelle (%)": 2.0},
            {"Poste": "Assurances", "Montant annuel HT (Année 1)": 800.0,
             "Évolution annuelle (%)": 2.0},
            {"Poste": "Honoraires comptables", "Montant annuel HT (Année 1)": 1500.0,
             "Évolution annuelle (%)": 2.0},
            {"Poste": "Publicité / marketing", "Montant annuel HT (Année 1)": 2000.0,
             "Évolution annuelle (%)": 2.0},
            {"Poste": "Télécom / internet", "Montant annuel HT (Année 1)": 1200.0,
             "Évolution annuelle (%)": 2.0},
        ]),

        # Autres impôts et taxes annuels (hors IS et TVA)
        "autres_taxes": pd.DataFrame([
            {"Libellé": "CFE / taxes locales", "Montant annuel": 0.0},
        ]),

        "dividendes": pd.DataFrame([
            {"Année": 1, "Montant": 0.0},
            {"Année": 2, "Montant": 0.0},
            {"Année": 3, "Montant": 0.0},
        ]),
    }


def ensure_annees_columns(df, n_annees, prefix="Année", fill_value=0.0):
    """S'assure que le DataFrame a bien une colonne par année du projet."""
    for i in range(1, n_annees + 1):
        col = f"{prefix} {i}"
        if col not in df.columns:
            df[col] = fill_value
    return df
