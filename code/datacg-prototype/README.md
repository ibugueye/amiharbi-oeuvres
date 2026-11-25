# DataCG — prototype fonctionnel

Prototype démontrant le concept du SaaS décrit dans le document d'architecture :
une plateforme combinant **formation en ligne** (contenu du livre *Data Science &
Contrôle de Gestion*) et **ateliers analytiques interactifs** (les 4 ateliers du
livre, exécutés en direct sur des données réelles ou importées par l'utilisateur).

## Ce qui est réellement fonctionnel dans ce prototype

- Les quatre ateliers (`pipelines/ventes.py`, `credit.py`, `segmentation.py`,
  `agriculture.py`) sont de vrais pipelines pandas / scikit-learn — repris et
  adaptés des scripts écrits pour le livre — pas des résultats simulés. Cliquer
  sur « Lancer l'analyse » entraîne réellement les modèles et affiche les vraies
  métriques obtenues sur le jeu de données choisi.
- L'import de fichier CSV personnel fonctionne, avec validation de schéma : un
  fichier dont les colonnes ne correspondent pas à ce qu'attend l'atelier
  affiche un message d'erreur explicite plutôt qu'un plantage — la mitigation
  décrite dans le document d'architecture (§ Risques).
- Le contenu de la page « Formation » (6 parties, 41 chapitres, extraits) est
  extrait automatiquement du manuscrit réel du livre.

## Ce qui est simulé (prototype de démonstration, pas encore branché à une base)

- L'authentification (un seul profil étudiant et un seul profil formateur,
  choisis par menu déroulant).
- La progression et la cohorte (« Mes cohortes ») : données factices en mémoire
  de session, réinitialisées à chaque redémarrage.
- Il n'y a pas de base de données ni de compte persistant — voir le document
  d'architecture pour ce que cela impliquerait en V1.

## Lancer le prototype en local

```bash
cd app
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Puis ouvrir http://localhost:8501 dans un navigateur.

## Structure

```
app/
  streamlit_app.py       point d'entrée (interface, navigation, rôles)
  pipelines/
    common.py             validation de schéma partagée
    ventes.py              Atelier 1 — prévision des ventes (régression)
    credit.py               Atelier 2 — scoring crédit (classification)
    segmentation.py          Atelier 3 — segmentation clientèle (clustering)
    agriculture.py            Atelier 4 — rendement agricole (régression)
  data/
    *.csv                  jeux de données pédagogiques (mêmes données que le livre)
    course_content.json    structure des 6 parties / 41 chapitres, extraits réels
```
