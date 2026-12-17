# Dictionnaire des données synthétiques de Mbokk (chapitre 15)

Générées par `python -m mbokk.donnees.synthetiques --sortie donnees/ [--clients 5000] [--graine 2027]`.
Même graine et mêmes paramètres : mêmes données, à l'identique. Montants en francs CFA (XOF), entiers.

**Ces données sont fabriquées.** Elles servent à développer, tester, former et mettre au point
des modèles. Aucun modèle n'est mis en service sans validation sur des données réelles.

## clients.csv — une ligne par cliente

| Colonne | Sens |
|---|---|
| client | Identifiant fictif, `C00000` à `C04999` |
| profil | commercante, salarie, etudiant, artisan, famille |
| quartier | Quartier de Dakar et environs (les contacts sont surtout dans le même quartier) |
| inscription | Date d'inscription, dans les 60 premiers jours |
| niveau | Niveau de compte du chapitre 6 : 1, 2 ou 3 |

## operations.csv — une ligne par opération

| Colonne | Sens |
|---|---|
| operation | Numéro d'ordre |
| jour, heure | Date, heure entière de 7 à 21 |
| type | depot, retrait (chez un agent), envoi (entre clientes), reception (salaire, diaspora) |
| client | Cliente qui initie l'opération (expéditrice pour un envoi) |
| contrepartie | Destinataire d'un envoi ; vide sinon |
| montant | Montant positif, arrondi à 500 F pour l'activité normale |
| agent | Agent `A000`…`A049` pour les dépôts et retraits ; vide sinon |

## cotisations.csv — une ligne par cotisation attendue

cercle, tour, client, cotisation (1 000 à 10 000 F), echeance, payee_le, retard_jours (0 = à l'heure).
Toutes les cotisations finissent payées ; seul le retard varie. Un tour par semaine.

## prets.csv — une ligne par prêt accordé

pret, client, accorde_le (à partir du 4e mois), montant (5 à 15 jours de revenu, arrondi à 5 000 F),
duree_jours (30), defaut (1 = non remboursé, 0 = remboursé). Pas de remboursement partiel.

## fraude.csv — une ligne par fraude injectée (étiquettes)

client, scenario (compte_de_passage, fractionnement), debut.

- compte_de_passage : 8 à 40 envois de 5 000 à 10 000 F reçus en un ou deux jours de comptes
  inconnus, puis tout ressort deux jours après le début, en 3 à 7 envois vers un même compte.
- fractionnement : 4 à 8 dépôts sur trois jours, juste sous un seuil illustratif de 100 000 F.

## verite.csv — caractéristiques cachées : NE JAMAIS UTILISER COMME VARIABLES

revenu_journalier (log-normal), regularite (bêta 4,2), fiabilite (bêta 5,1.6).
Elles gouvernent tout le reste. Elles servent seulement à vérifier ce qu'un modèle a retrouvé.

## Hypothèses (à confronter aux données du pilote)

- Parts et revenus des profils : table `PROFILS` du générateur.
- Salaire le 28, envois de la diaspora le 5, activité +25 % en fin de mois.
- Pic avant la Tabaski (vers le 17 mai 2027, date approximative) : jusqu'à 2,5 fois la veille.
- Taux de défaut visé : 8 %. Le défaut dépend de la fiabilité, de la régularité, du revenu et
  d'un bruit aléatoire (accidents de la vie).
- 12 comptes de passage et 8 fractionneurs pour 5 000 clientes.

## Ce que les données ne contiennent pas

Cartes, paiements chez des partenaires, canaux, remboursements partiels, impayés de tontine.

## Définitions des indicateurs (voir l'étude de cas du chapitre 15)

- Volume des envois : somme des envois, nette des annulations rattachées.
- Cliente active sur une période : au moins une opération qu'elle a initiée sur la période.
