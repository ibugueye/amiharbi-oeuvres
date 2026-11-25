DATASET DE MODÉLISATION — UEMOA (panel 2012-2025)
====================================================
Fichiers : dataset_modelisation_UEMOA.csv / .xlsx
Format : panel long (8 pays x 14 années = 112 lignes)
Encodage CSV : UTF-8 avec BOM (compatible Excel FR, Stata, R, Python)

DICTIONNAIRE DES VARIABLES
--------------------------
pays                            Texte    Nom du pays
code                            Texte    Code ISO3
annee                           Entier   Année d'observation (2012-2025)

--- RÉEL, complet (112/112 lignes) ---
croissance_pib_reel_pct         Float    Croissance du PIB réel (%). Source : FMI WEO DataMapper, extrait 13/07/2026.
inflation_ipc_pct               Float    Inflation, prix à la consommation (%). Source : FMI WEO DataMapper.
instabilite_politique           Float    Indice 0 / 0,5 / 1 codé à partir de la chronologie réelle des coups
                                          d'État et transitions (Mali 2021+, Burkina Faso 2022+, Niger 2023
                                          [0,5 en 2023, coup en cours d'année] puis 2024+, Guinée-Bissau 2022
                                          [tentative, 0,5], Sénégal 2025 [choc de gouvernance, 0,5]).

--- RÉEL, uniquement 2023 (8/112 lignes) ---
dette_pib_pct                    Float    Dette publique / PIB (%). Source : mémoire, ch. 5.2 (Banque de France 2024).
deficit_pib_pct                  Float    Solde budgétaire global / PIB (%). Idem.
service_dette_recettes_pct       Float    Service de la dette / recettes fiscales (%). Idem.
cpia_score                       Float    Note de gouvernance CPIA (Banque mondiale), 2023.

--- RÉEL, partiel (22/112 lignes : 8 en 2023 + 6 en 2024 + 8 en 2025) ---
spread_cible_pdb                 Float    VARIABLE DÉPENDANTE. Spread à 3 ans vs Côte d'Ivoire, en points de
                                          base. 2023 : mémoire (Banque de France 2024). 2024 (déc.) : mémoire,
                                          6 pays. 2025 : calculé par mes soins à partir des adjudications
                                          réelles à 3 ans publiées dans les rapports mensuels "Situation du
                                          Marché des Titres Publics" (SMTP) d'UMOA-Titres pour janvier, juin et
                                          décembre 2025 (moyenne annuelle des 3 points). Voir méthode ci-dessous.

MÉTHODE DE CALCUL DU SPREAD 2025 (nouveau)
-------------------------------------------
Pour chaque mois (janvier, juin, décembre 2025), les taux moyens pondérés des adjudications
d'OAT à 3 ans ont été relevés pays par pays dans les rapports SMTP officiels d'UMOA-Titres
(umoatitres.org/wp-content/uploads/.../UT-SMTP-*.pdf). Le spread = taux du pays − taux de la
Côte d'Ivoire (référence), le même mois. La valeur annuelle 2025 retenue est la moyenne simple
des 3 mois disponibles. Détail mois par mois : voir spreads_mensuels_reels_UEMOA.csv (fichier
séparé, 29 observations réelles, plus fine que le panel annuel — inclut aussi 2 points de 2026
non intégrés au panel car hors période 2012-2025).
Limites : échantillon de 3 mois sur 12 par an (pas les 12), le Bénin et le Togo n'ont pas émis
d'OAT à 3 ans sur tous les mois collectés (valeurs manquantes partielles compensées par la
moyenne des mois disponibles). Une collecte mois par mois complète améliorerait la précision.

--- MANQUANT (0/112 lignes, à collecter) ---
maturite_moyenne_annees          Float    Maturité moyenne pondérée des émissions. À collecter : UMOA-Titres.
liquidite_bancaire                Float    Liquidité globale du système bancaire (encours BCEAO). À collecter : BCEAO.
part_bancaire_detenteurs_pct      Float    Part des banques résidentes dans la détention des titres. À collecter : UMOA-Titres.
programme_fmi_actif               Float    Indicatrice (0/1) de programme FMI actif, par pays-année. À collecter : imf.org.

PRIORITÉ DE COLLECTE
--------------------
1. spread_cible_pdb — la variable dépendante, pour les 98 lignes manquantes (umoatitres.org).
2. dette_pib_pct, deficit_pib_pct, service_dette_recettes_pct, cpia_score — pour les 104 lignes
   manquantes (BCEAO, FMI Article IV, Commission UEMOA, Banque mondiale CPIA).
3. maturite_moyenne_annees, liquidite_bancaire, part_bancaire_detenteurs_pct, programme_fmi_actif —
   entièrement à construire.

USAGE RECOMMANDÉ
-----------------
Python (pandas) :
    import pandas as pd
    df = pd.read_csv("dataset_modelisation_UEMOA.csv")
    df = df.set_index(["code","annee"])   # pour usage avec linearmodels (PanelOLS)

Stata :
    import delimited "dataset_modelisation_UEMOA.csv", clear
    encode code, gen(code_id)
    xtset code_id annee

R :
    df <- read.csv("dataset_modelisation_UEMOA.csv")
    library(plm)
    pdata <- pdata.frame(df, index = c("code","annee"))
