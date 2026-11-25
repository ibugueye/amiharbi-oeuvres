# IA de Contrôle de Gestion — Prototype

Prototype fonctionnel d'une IA dédiée au contrôle de gestion : automatisation des rapports
financiers, analyse prédictive des dépenses et détection d'anomalies budgétaires. Ce projet
correspond à une implémentation concrète du plan en 6 étapes discuté initialement (définition
des objectifs, collecte des données, choix technologiques, construction du modèle, interface
utilisateur, évaluation).

Le pipeline tourne aujourd'hui sur des **données synthétiques** générées automatiquement
(`src/generate_sample_data.py`), pour que tout soit testable immédiatement sans accès à un
système comptable réel. Remplacer `data/transactions.csv` et `data/budgets.csv` par un export
de votre ERP suffit à faire tourner l'ensemble sur vos vraies données.

## Ce que fait le prototype

- **Nettoyage des données** (`src/data_prep.py`) : suppression des doublons, traitement des
  valeurs manquantes, calcul des écarts budgétaires par mois et par centre de coût.
- **Prévision** (`src/forecasting.py`) : modèle ARIMA (statsmodels) par centre de coût, avec
  repli automatique sur une régression linéaire si l'historique est trop court. Horizon par
  défaut : 3 mois, avec intervalle de confiance à 80 %.
- **Détection d'anomalies** (`src/anomaly_detection.py`) : Isolation Forest (scikit-learn) sur
  les transactions individuelles, complété par des règles métier explicites sur les écarts
  budgétaires (seuils configurables).
- **Rapports automatiques** (`src/report_generator.py`) : classeur Excel multi-onglets (KPIs,
  budget vs réel, prévisions, anomalies, alertes) et résumé exécutif en Markdown.
- **Dashboard interactif** (`src/dashboard_builder.py`) : page HTML autonome (Plotly), avec
  support clair/sombre, tendance + prévision, comparaison budget/réel, détection d'anomalies
  visuelle et tables triables.

## Installation

```bash
python3 -m venv venv && source venv/bin/activate   # optionnel mais recommandé
pip install -r requirements.txt
```

## Utilisation

```bash
# Pipeline complet sur les données déjà présentes dans data/
python3 main.py

# Régénérer des données de démonstration puis lancer le pipeline
python3 main.py --regenerate
```

Fichiers produits dans `output/` :

| Fichier | Contenu |
|---|---|
| `rapport_controle_gestion.xlsx` | KPIs, budget vs réel, prévisions, anomalies, alertes |
| `rapport_controle_gestion.md` | Résumé exécutif prêt à coller dans un email |
| `dashboard.html` | Dashboard interactif à ouvrir dans un navigateur |

Chaque module (`src/*.py`) peut aussi être exécuté isolément (`python3 src/forecasting.py`,
etc.) pour inspecter son résultat pendant le développement.

## Utiliser vos vraies données

1. Exportez vos transactions et votre budget depuis votre ERP / comptabilité au format des
   fichiers `data/transactions.csv` (`transaction_id, date, cost_center, amount, vendor`) et
   `data/budgets.csv` (`month, cost_center, budgeted_amount`).
2. Remplacez les fichiers dans `data/`.
3. Lancez `python3 main.py` (sans `--regenerate`).
4. Ajustez les seuils si besoin : `CONTAMINATION` et `BUDGET_VARIANCE_ALERT_PCT` dans
   `src/anomaly_detection.py`, `FORECAST_HORIZON_MONTHS` dans `src/forecasting.py`.

## Limites actuelles du prototype

Le modèle ARIMA est ajusté indépendamment par centre de coût, sans variables exogènes (pas de
prise en compte de la saisonnalité métier fine, des événements one-off, ou des facteurs macro).
L'Isolation Forest est entraîné à chaque exécution sur l'historique disponible, sans mémoire
d'une exécution à l'autre. Ce sont les points naturels à améliorer avant une mise en production
sur données réelles — voir la section suivante pour la trajectoire vers un vrai produit.

---

## De prototype à SaaS multi-clients

Cette section décrit comment faire évoluer ce prototype (un script qui tourne en local sur un
jeu de fichiers) vers un produit SaaS que plusieurs entreprises clientes utiliseraient de façon
autonome et sécurisée. L'objectif n'est pas de tout coder d'un coup, mais de poser une
architecture cohérente et d'avancer par étapes.

### Principe de séparation des clients (multi-tenancy)

Chaque module actuel (`data_prep`, `forecasting`, `anomaly_detection`, `report_generator`,
`dashboard_builder`) est déjà écrit sans état global caché, ce qui facilite la transition : il
suffit de paramétrer chaque appel par un `tenant_id` et de faire pointer le chargement des
données sur les tables de ce client plutôt que sur des fichiers CSV locaux.

L'approche recommandée pour démarrer est l'isolation logique par ligne (*row-level security*)
dans une base PostgreSQL unique : chaque table porte une colonne `tenant_id`, et des politiques
RLS empêchent une requête d'un client de voir les lignes d'un autre, même en cas de bug
applicatif. C'est moins coûteux à opérer qu'un schéma ou une base par client, et suffisant
jusqu'à plusieurs centaines de clients. Une base dédiée par client (ou par grand compte) reste
une option pour les clients ayant des exigences de conformité fortes (secteur bancaire,
hébergement dédié).

### Ingestion des données

Le point le plus critique d'un vrai SaaS de contrôle de gestion est la connexion aux systèmes
sources du client (ERP, comptabilité, CRM), qui remplace le `generate_sample_data.py` actuel.
Deux briques sont nécessaires : des connecteurs vers les outils courants (SAP, Sage, Odoo,
QuickBooks, NetSuite) via leurs API ou des exports planifiés, et une couche d'ingestion
(Airbyte, Fivetran, ou un pipeline maison basé sur des jobs planifiés) qui normalise ces
formats hétérogènes vers le schéma commun `transactions` / `budgets` déjà utilisé ici. Chaque
ingestion doit être tracée (source, date, nombre de lignes) pour permettre l'audit et le
diagnostic en cas d'écart.

### API et exécution du pipeline

Les modules Python actuels s'exposent naturellement comme une API REST (FastAPI est un choix
naturel, cohérent avec l'écosystème pandas/scikit-learn déjà utilisé) : un endpoint
d'ingestion, un endpoint de déclenchement de prévision, un endpoint de récupération des
anomalies, un endpoint de génération de rapport. Les traitements longs (entraînement ARIMA sur
tous les centres de coût de tous les clients, génération de rapports) doivent être exécutés en
tâches asynchrones (Celery avec Redis, ou un service géré comme AWS Step Functions) plutôt
qu'en synchrone dans la requête HTTP, avec un ordonnanceur pour les exécutions planifiées
(rapport mensuel automatique le 1er de chaque mois, par exemple).

### Interface utilisateur

Le dashboard HTML statique généré par `dashboard_builder.py` est adapté à une démonstration ou
à un envoi par email, mais un produit SaaS a besoin d'une application web à part entière (React
ou équivalent) qui consomme l'API plutôt que de régénérer un fichier HTML à chaque fois : cela
permet l'authentification, la navigation entre clients pour les équipes internes, les filtres
interactifs, et des alertes en temps réel (WebSocket ou polling) quand un nouvel écart
budgétaire critique est détecté.

### Authentification, sécurité et conformité

Attendus pour un produit destiné à des directions financières : authentification via OAuth2 /
OIDC avec option SSO (SAML) pour les grands comptes, contrôle d'accès par rôle (contrôleur de
gestion, direction, lecture seule), chiffrement des données au repos et en transit, et
hébergement des données en Europe si les clients sont européens (contrainte RGPD sur les
données financières). Un journal d'audit (qui a vu quoi, qui a modifié quel seuil) devient
nécessaire dès les premiers clients, pas seulement à l'échelle.

### Facturation et modèle économique

Le découpage naturel pour la facturation est le nombre de centres de coût suivis, le nombre
d'utilisateurs, ou le volume de transactions ingérées par mois — Stripe Billing gère bien ce
type d'abonnement par paliers. Une version d'essai limitée (par exemple un seul centre de coût,
historique de 3 mois) permet de qualifier l'intérêt d'un prospect avant l'onboarding complet.

### Feuille de route suggérée

Une trajectoire raisonnable est de valider d'abord le produit avec un ou deux clients pilotes
sur une architecture mono-tenant simplifiée (ce qui est proche de l'état actuel du prototype,
avec juste l'ajout d'une vraie source de données et d'une authentification basique), puis
d'introduire la séparation multi-tenant et l'API une fois le besoin confirmé, et enfin
d'investir dans la facturation en libre-service, les connecteurs ERP additionnels et
l'automatisation complète (ré-entraînement périodique des modèles, alerting proactif) une fois
plusieurs dizaines de clients actifs. Coder la version multi-tenant avant d'avoir un premier
client qui paie est le piège le plus courant à éviter.

## Stack technique (résumé)

| Couche | Prototype actuel | Cible SaaS |
|---|---|---|
| Données | fichiers CSV locaux | PostgreSQL (RLS) + connecteurs ERP |
| Traitement | scripts Python séquentiels | API FastAPI + tâches async (Celery) |
| Prévision | ARIMA / régression, ré-exécuté à chaque run | modèles versionnés, ré-entraînement planifié |
| Interface | fichier HTML statique | application web (React) sur l'API |
| Auth | aucune | OAuth2/OIDC, SSO, RBAC |
| Facturation | — | Stripe Billing par paliers |
