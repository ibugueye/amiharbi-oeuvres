# 0004 — Les événements restent dans PostgreSQL au lancement

**Statut** : adoptée (chapitre 15). **À revoir** : voir les seuils ci-dessous.

## Contexte
Les domaines doivent publier leurs changements (entrepôt, notifications, conformité) sans
risque de perte ni d'événement fantôme.

## Décision
Boîte d'envoi transactionnelle : table `evenements` écrite dans la même transaction que les
données. Consommateurs lisant par (xid, id), seulement les transactions plus anciennes que la
plus ancienne en cours, curseur avancé dans la même transaction que le traitement.

## Seuils qui déclencheraient un bus dédié (relais de la boîte d'envoi)
- Plus de cinq consommateurs, ou des consommateurs gérés par une autre équipe.
- Retard d'un consommateur au 95e centile supérieur à une minute pendant une semaine.
- Besoin de relire plus de trois mois d'événements pour un nouvel usage.

## Conséquences
- Pas de nouvel outil à exploiter au lancement.
- Une transaction laissée ouverte bloque les consommateurs : alerte sur l'âge de la plus
  ancienne transaction (chapitre 20).
- La table est partitionnée par mois et archivée quand tous les consommateurs sont passés.
