# 0005 — Les migrations s'appliquent avant le déploiement, et restent compatibles

**Statut** : adoptée (chapitre 19).

## Décision
- Une tâche dédiée applique les migrations avant de déployer la nouvelle version.
  L'application ne migre jamais au démarrage.
- Toute migration est compatible avec la version précédente du code, qui tourne encore
  pendant le déploiement : on étend d'abord (ajout), on contracte plus tard (suppression),
  dans une livraison distincte.
- Un verrou consultatif PostgreSQL empêche deux migrations simultanées.
- `/pret` répond 503 tant que des migrations du code ne sont pas appliquées : une copie
  plus récente que la base ne reçoit pas de trafic.

## Conséquences
Renommer une colonne prend trois livraisons. C'est le prix d'un service sans interruption.
