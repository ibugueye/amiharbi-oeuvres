# ─────────────────────────────────────────────────────────────────
# Code 65 / Secteur 5 — Python 3
# [★  EXERCICE CORRIGÉ]  Architecture du projet integrateur Holmarcom
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  3 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

# ─── Structure de projet recommandee ──────────────────────────
# holmarcom-ds/
# |-- data/
# |   |-- raw/          # donnees brutes (ne jamais modifier)
# |   |-- processed/    # donnees nettoyees (Bronze->Silver->Gold)
# |   |-- features/     # features engineerees
# |-- models/
# |   |-- tresorerie/   # modeles Prophet par filiale
# |   |-- scoring/      # modele XGBoost partenaires
# |   |-- stocks/       # modele LightGBM SKU
# |-- pipelines/
# |   |-- ingestion.py  # extract depuis ERP Sage Maroc
# |   |-- transform.py  # pipeline Bronze -> Gold
# |   |-- train.py      # entrainement + MLflow logging
# |   |-- serve.py      # FastAPI scoring
# |-- dashboards/
# |   |-- app.py        # Dash DAF dashboard
# |-- reporting/
# |   |-- esg_pipeline.py # CSRD automatique
# |-- tests/            # tests unitaires + integration
# |-- notebooks/        # exploration (ne pas mettre en prod)
# |-- mlflow.db         # tracking experiments
# |-- README.md

# ─── Deliverable attendu pour chaque chantier ─────────────────
livrables = {
    'Chantier 1 — Tresorerie': [
        'Notebook exploration + validation saisonnalite Ramadan',
        'Pipeline de retraining Prophet automatique (Airflow DAG)',
        'Application Dash deployee (Docker) avec auth utilisateurs',
        'Documentation technique + guide utilisateur DAF',
    ],
    'Chantier 2 — Scoring partenaires': [
        'Audit qualite donnees OMPIC + donnees internes',
        'Modele XGBoost + SHAP avec rapport explicabilite par partenaire',
        'API FastAPI de scoring en temps reel (<50ms)',
        'Documentation conformite CNDP Maroc',
    ],
    'Chantier 3 — Stocks agroalimentaire': [
        'Modele forecast hierarchique (Top-Down + Bottom-Up reconciliation…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
        'Systeme EOQ dynamique avec contrainte peremption',
        'Dashboard operationnel equipe supply chain',
        'Rapport ROI : valorisation reduction pertes peremption',
    ],
    'Chantier 4 — ESG CSRD': [
        'Pipeline de collecte KPIs ESG depuis sources multiples',
        'Calcul automatise des 12 indicateurs ESRS obligatoires',
        'Export XBRL compatible Commission Europeenne',
        'Dashboard suivi ESG temps reel pour Comite de Direction',
    ],}
 print('=== PLAN DE PROJET HOLMARCOM — DATA SCIENCE TRANSFORMATION ===') for chantier, items in livrables.items():
    print(f'\ [{chantier}]')
    for item in items:
        print(f'  [] {item}')
 # Estimation ROI global roi_estime = {
    'Tresorerie predictive': '450k MAD/an (reduction cout credit
CT)',
    'Scoring partenaires'  : '1.2M MAD/an (reduction creances
douteuses)',
    'Stocks peremption'    : '800k MAD/an (reduction pertes Centrale
Laiti…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    'ESG CSRD'             : '300k MAD/an (economie frais conseil externe)…} print('\ === ROI ESTIME ANNUEL ===') total = 0 for chantier, roi in roi_estime.items():  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    print(f'  {chantier:<35}: {roi}') print(f'\
  TOTAL ROI ESTIME : 2.75 M MAD/an') print(f'  INVESTISSEMENT   : 1.20 M MAD (equipe + outils + formation)') print(f'  ROI ANNUALISE    : 2.3x — payback < 6 mois')
