# 0003 — Un envoi au statut inconnu n'est jamais remboursé automatiquement

- Statut : acceptée
- Date : premier mois du pilote, après l'incident PI-SPI d'un samedi soir
- Décideurs : Khadim Sarr, Aïssatou Ndiaye, Marème Faye

## Contexte

Quand un rail ne répond pas, Mbokk ne sait pas si les fonds sont partis. Rembourser
la cliente « pour la rassurer » peut payer deux fois le même envoi, puisque les
paiements instantanés sont irrévocables.

## Décision

Un envoi sans réponse reste « envoyé », fonds en transit. Le système interroge le rail
avec des délais croissants. Après 24 heures, le paiement est marqué « à examiner » et
une personne de l'équipe des opérations le traite avec le rail. Seule une réponse
négative du rail déclenche le remboursement.

## Conséquences

- La cliente peut attendre plusieurs heures dans les cas rares ; le service client a un
  message dédié, qui explique que l'argent n'est ni perdu ni parti deux fois.
- Le contrôle « transit de plus de 24 heures » du chapitre 5 alimente la file des
  paiements à examiner.
