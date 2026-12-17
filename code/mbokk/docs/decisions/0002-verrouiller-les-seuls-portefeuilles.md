# 0002 — Ne verrouiller que les portefeuilles

- Statut : acceptée
- Date : semaine 4, après le test de charge
- Décideurs : Khadim Sarr, Seynabou Diop

## Contexte

La première version verrouillait tous les comptes d'une écriture. Le compte de frais
`FRAIS-XOF` est touché par presque tous les envois : tous les envois s'attendaient
les uns les autres, et le débit plafonnait.

## Décision

Seuls les comptes dont le solde a un plancher à protéger (`client = true`) sont
verrouillés, dans l'ordre de leurs codes. Les comptes internes ne le sont pas.

## Conséquences

- Les envois entre clients différents passent en parallèle.
- Un compte interne ne peut pas être protégé contre un solde négatif par ce mécanisme ;
  les contrôles quotidiens (chapitre 5) le surveillent.
