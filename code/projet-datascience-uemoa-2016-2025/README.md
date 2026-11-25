# Projet Data Science UEMOA 2016-2025

## Objectif
Analyser les déterminants de la prime de risque souverain, l'efficience du financement public et la soutenabilité de la dette des huit pays de l'UEMOA.

## Structure
- `data/` : bases collectées et classeur Excel source.
- `notebooks/` : notebook reproductible.
- `src/` : scripts d'analyse.
- `figures/` : visualisations.
- `tables/` : résultats statistiques et économétriques.
- `reports/` : rapport PDF.

## Résultats principaux
- 80 observations pays-années et 65 spreads disponibles.
- Meilleur modèle hors pays : Ridge, RMSE 1.13, R2 0.35.
- Validation temporelle 2023-2025 difficile : R2 -0.33.
- Variables de marché, notamment le taux de couverture, améliorent la généralisation.

## Exécution
Ouvrir le notebook depuis la racine du projet. Les chemins relatifs détectent automatiquement le dossier `data/`.
