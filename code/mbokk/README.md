# Mbokk

Code d'accompagnement du livre *Construire une plate-forme fintech*, d'Amiharbi Gueye.
Mbokk est une néobanque **fictive** : aucune donnée réelle, aucune clé réelle.

## Démarrer en cinq commandes

```bash
cp .env.exemple .env
make installer        # dans un environnement virtuel Python 3.12 ou plus
make base             # PostgreSQL 16 dans un conteneur
make migrer
make tests
```

Puis `make lancer` et ouvrez http://localhost:8000/docs.

## La démonstration

`make demo` lance l'API avec les routes de démonstration, puis ouvrez http://localhost:8000/demo.
La page joue le téléphone de Ndèye : elle s'enregistre comme un appareil (code SMS lu dans la
passerelle simulée), signe chaque requête comme l'application mobile et appelle les vraies routes.
À côté, les soldes, les écritures et les événements sont lus dans PostgreSQL. On peut y voir :

- un envoi entre clientes, puis le même devis renvoyé : même écriture, aucun doublon ;
- la même requête signée renvoyée telle quelle : refusée (anti-rejeu) ;
- un envoi PI-SPI quand le rail ne répond pas : pas de remboursement sur un silence, puis
  remboursement sur le refus définitif ;
- une cotisation, et la cagnotte versée quand le tour est complet ;
- une demande de crédit et ses raisons (grille d'exemple, non validée) ;
- un second téléphone, en quarantaine pendant 72 heures.

Le code secret de démonstration est 2468. Utilisez une base dédiée (par exemple `mbokk_demo`) :
les routes `/demo` n'ont pas d'authentification et ne doivent jamais être activées ailleurs
que sur un poste de développement.

## Organisation

| Dossier | Contenu |
|---|---|
| `src/mbokk/` | Le code, un sous-dossier par domaine (chapitre 4) |
| `migrations/` | Les changements de schéma de la base, numérotés, jamais modifiés une fois appliqués |
| `tests/` | Les tests ; chacun part d'une base vide |
| `scripts/` | Outils ponctuels (mesure du débit…) |
| `exemples/` | Scripts qui produisent les tableaux des chapitres 16, 17, 22 et 23 |
| `docs/decisions/` | Les fiches de décision d'architecture |
| `docs/donnees/` | Le dictionnaire des données synthétiques |
| `docs/exploitation/` | Plan de reprise, fiches de réponse aux alertes, ouverture d'une cellule |
| `deploy/` | Exemple de déploiement à deux copies |

La carte complète, domaine par domaine et chapitre par chapitre, est dans l'annexe C du livre.

## Règles du dépôt

- Un domaine n'importe d'un autre domaine que son module `api` (vérifié par `tests/test_frontieres.py`).
- Seul le grand livre modifie l'argent.
- Aucun secret, aucune donnée réelle dans le dépôt.
- `make verifier` doit passer avant toute fusion.

Licence : Apache 2.0.
