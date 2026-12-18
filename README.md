# Les œuvres d'Ibrahima Gueye (Amiharbi Gueye)

Auteur originaire de Ngor, sur la presqu'île du Cap-Vert, à Dakar. Contrôle de gestion, réseaux et télécommunications, administration des systèmes, sciences des données.

Ce dépôt rassemble le **code, les applications et les jeux de données** qui accompagnent mes livres et mes formations. Le texte intégral des livres n'est pas ici : ils sont publiés sur Amazon KDP.

---

## Les livres

### Le cycle de Ngor (romans)

La mémoire de Ngor, la transmission entre générations, les transformations du village et les savoirs nés de la relation quotidienne avec la mer.

| Titre | |
|---|---|
| Xataxeli — Le roman de Baye Jupiter Gueye | roman |
| Demba — Le pacte de Baye Sogui | roman |
| Thiome — La Rencontre de Wasya | roman |
| Ndika — Le passeur de Xataxeli | roman |
| Baye Moutou — L'héritage de Baye Mor Gueye | roman |
| MaCoumba — Le coquillage de Mayma Pone | roman |
| L'Esprit des lieux — Roman historique de Ngor | roman |
| La part des vivants | roman |
| Les Bergers de la mer | roman |
| Le nœud du pagne | roman |
| Les mains vides | roman |
| Le grand mensonge | roman |
| La seconde marée | roman |
| La dette de Ngor | roman |
| Ceux qui n'ont pas de titre — Le roman de l'hôtel de Ngor | roman |
| Le bol qui ne se vide jamais | roman |
| Le Géant de Yeur | roman |
| Le Réveil du Géant | roman |
| La Tortue d'or de Ngor | roman |
| Les Vagues de la destinée | roman |
| Docteurs sans milliards | roman |
| La fille qui comptait les ombres | roman de vulgarisation (data science) |

### Essais

| Titre | |
|---|---|
| La Société Ngoroise | essai sur le village de Ngor |
| Les Hommes du Déshonneur | chronique |

### Manuels — data science, finance, IA

| Titre | Code associé |
|---|---|
| Contrôle de gestion & data science | [`code/scripts-python`](code/scripts-python), [`code/datacg-prototype`](code/datacg-prototype), [`code/finance-ai-controller`](code/finance-ai-controller) |
| Des données fiables aux modèles utiles | [`code/scripts-python`](code/scripts-python) |
| Optimiser, simuler, décider | [`code/scripts-python`](code/scripts-python) |
| Portefeuille, biais et stratégie (finance de marché) | [`code/scripts-python`](code/scripts-python) |
| Finance et data science en zone UEMOA | [`code/projet-datascience-uemoa-2016-2025`](code/projet-datascience-uemoa-2016-2025), [`code/dataumoa`](code/dataumoa) |
| Python pour la finance | [`code/finance-interactive-app`](code/finance-interactive-app) |
| Data science et banque | |
| La data science et les assurances | |
| La data science et la réassurance | |
| Le scoring de crédit de A à Z | |
| La data science et l'audit | |
| Data science, analyse financière et audit | |
| La data science et la distribution | |
| La data science et la logistique | |
| Data science et marketing | |
| Analyse de données marketing, d'Excel à Python | |
| Data Science et Hôpital | |
| Hôtellerie et data science | |
| Gestion hôtelière de A à Z | |
| Data Science & Gestion — Le guide du manager data-driven | |
| Data Science et Intelligence Artificielle | |
| Apprendre des données (apprentissage statistique avec Python) | |
| Les Fondations de l'IA | |
| Le harnais des agents IA | |
| L'IA en s'amusant | |
| Chef de projet data | |
| Statistiques et simulation avec Python | [`code/statistiques-simulation`](code/statistiques-simulation) |
| Le modèle AMIHARBI — De la donnée à la décision | [`code/modele-amiharbi`](code/modele-amiharbi) |
| Kaggle au Sénégal | [`code/amiharbi-sector-datasets`](code/amiharbi-sector-datasets) |
| Construire une plate-forme fintech | [`code/mbokk`](code/mbokk) |

---

## Le code

| Dossier | Contenu |
|---|---|
| [`code/scripts-python`](code/scripts-python) | 66 scripts des manuels : contrôle de gestion, prévision, scoring, optimisation (PuLP), Monte Carlo, finance de marché, SYSCOHADA, mobile money, hôtellerie, MLOps |
| [`code/projet-datascience-uemoa-2016-2025`](code/projet-datascience-uemoa-2016-2025) | Prime de risque souveraine et soutenabilité de la dette des 8 pays de l'UEMOA : données, notebooks, figures, rapport |
| [`code/dataumoa`](code/dataumoa) | Jeu de données de modélisation UEMOA et spreads mensuels |
| [`code/datacg-prototype`](code/datacg-prototype) | DataCG : formation en ligne + ateliers analytiques (Streamlit) |
| [`code/finance-ai-controller`](code/finance-ai-controller) | IA de contrôle de gestion : prévisions, détection d'anomalies, rapports automatiques |
| [`code/business-plan-app`](code/business-plan-app) | Générateur de business plan financier avec rapport PDF (Streamlit) |
| [`code/finance-interactive-app`](code/finance-interactive-app) | Cours interactif de finance et trésorerie (Streamlit) |
| [`code/amiharbi-simulation-phase9`](code/amiharbi-simulation-phase9) | Simulation stratégique multi-pages (Streamlit) |
| [`code/amiharbi-sector-datasets`](code/amiharbi-sector-datasets) | Jeux de données sectoriels : finance, télécom, hôtellerie, assurance, secteur public |
| [`code/mbokk`](code/mbokk) | Mbokk, néobanque fictive du livre *Construire une plate-forme fintech* : API FastAPI et PostgreSQL (grand livre, paiements, tontine, crédit, fraude, conformité, cellules), 195 tests, avance sur encaissements, démonstration dans le navigateur (`make demo`) |

Mbokk se lance autrement : voir [`code/mbokk/README.md`](code/mbokk/README.md) (`make installer`, `make migrer`, `make tests`, `make demo`).

Pour lancer une application Streamlit :

```bash
cd code/<dossier>
pip install -r requirements.txt
streamlit run <fichier>.py
```

Les données des applications sont synthétiques ou issues de sources publiques citées dans chaque dossier.

---

© Ibrahima Gueye. Le code est partagé pour l'apprentissage ; les textes des livres restent protégés.
