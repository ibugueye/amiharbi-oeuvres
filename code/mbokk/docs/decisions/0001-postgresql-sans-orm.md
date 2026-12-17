# 0001 — PostgreSQL, et du SQL écrit à la main pour le grand livre

- Statut : acceptée
- Date : semaine 1 du développement
- Décideurs : Khadim Sarr, Seynabou Diop

## Contexte

Le grand livre exige des transactions, des contraintes vérifiées par la base, des
verrous par ligne et des droits fins. L'équipe connaît Python ; elle doit pouvoir
lire et prouver chaque requête qui touche à l'argent.

## Décision

PostgreSQL 16 pour toutes les données opérationnelles. Le domaine grand livre écrit
ses requêtes SQL directement, avec psycopg 3, sans outil de correspondance
objet-relationnel (ORM). Les autres domaines pourront en utiliser un si l'équipe le juge utile.

## Conséquences

- Chaque requête du grand livre est lisible telle qu'elle s'exécute, et testée.
- Le schéma évolue par des fichiers de migration SQL numérotés.
- Plus de code à écrire pour les opérations simples ; c'est accepté pour ce domaine.
