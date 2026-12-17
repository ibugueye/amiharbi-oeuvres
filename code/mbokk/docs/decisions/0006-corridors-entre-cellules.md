# 0006 — Un envoi entre cellules est piloté par la cellule de départ

**Statut** : adoptée (chapitre 24).

## Décision
- Deux écritures, une par grand livre, liées par un identifiant commun et des clés
  d'idempotence dérivées (`corridor:<id>:depart`, `:arrivee`, `:retour`).
- La cellule de départ garde l'état et relance tant que l'arrivée ne répond pas.
- Remboursement seulement sur refus définitif de l'arrivée ; jamais sur un silence.
- Les positions de change des deux cellules se rapprochent chaque jour ; leur écart
  ne doit pas dépasser l'arrondi.
- Entre deux cellules réelles, les messages passent par la boîte d'envoi (chapitre 15).
  Aucune cellule ne lit la base d'une autre.

## Conséquences
Pas de transaction distribuée : la cohérence est atteinte par étapes, rejouables.
Une donnée personnelle minimale traverse la frontière (identifiant du bénéficiaire,
montant) : à déclarer aux autorités de protection des données des deux zones.
