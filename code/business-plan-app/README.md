# 📊 Générateur de Business Plan Financier

Application Streamlit permettant de construire les **états financiers prévisionnels complets**
de n'importe quel projet d'entreprise (start-up, commerce, société de services, etc.) et de
générer un **rapport PDF professionnel**, sur le modèle des dossiers de business plan classiques.

## Fonctionnalités

- Hypothèses générales (durée d'étude, devise, fiscalité IS/TVA, produits & services)
- Chiffre d'affaires prévisionnel par produit/service, réparti mensuellement (année 1)
- Investissements (corporels, incorporels, financiers) et amortissements linéaires
- Plan de financement (capital, comptes courants associés, subventions, emprunts, dividendes)
- Charges de personnel (poste par poste, avec charges sociales)
- Charges fixes / charges externes avec taux d'évolution annuel
- Calcul automatique :
  - **Compte de résultat** prévisionnel
  - **Bilan de départ** et **bilans** de fin d'exercice
  - **Plan de financement** (besoins / ressources, écarts annuels et cumulés)
  - **Besoin en fonds de roulement (BFR)**
  - **Plan de trésorerie mensuel** (année 1)
  - **Ratios clés** (marge, rentabilité, autonomie financière, seuil de rentabilité...)
- Génération d'un **rapport PDF complet** téléchargeable
- Sauvegarde / rechargement d'un projet (fichier `.bpk`)

## Installation

```bash
pip install -r requirements.txt
```

## Lancement

```bash
streamlit run app.py
```

L'application s'ouvre dans votre navigateur à l'adresse `http://localhost:8501`.

## Utilisation

1. Complétez les sections dans l'ordre du menu de gauche : **Hypothèses générales**,
   **Chiffre d'affaires**, **Investissements**, **Financement**, **Charges de personnel**,
   **Charges fixes & taxes**.
2. Consultez les **États financiers** calculés automatiquement au fil de la saisie.
3. Rendez-vous sur **Rapport complet (PDF)** pour générer et télécharger le dossier financier.

## Hypothèses de calcul (à connaître)

- Les amortissements sont calculés en **linéaire** sur la durée indiquée pour chaque investissement.
- Les emprunts sont amortis en **capital constant** ; les intérêts sont calculés sur le capital
  restant dû en début de période.
- Le BFR est estimé à partir des délais de règlement clients/fournisseurs et du délai de stockage
  renseignés pour chaque produit/service (méthode des jours de chiffre d'affaires / d'achats).
- Le plan de trésorerie mensuel (année 1) suppose, par simplification, que les encaissements
  interviennent le mois de facturation ; le décalage lié aux délais de paiement est pris en compte
  au niveau annuel via le calcul du BFR.
- Un déficit fiscal est automatiquement reporté sur les exercices suivants pour le calcul de l'IS.

⚠️ Cet outil produit une **simulation prévisionnelle** à partir des hypothèses saisies par
l'utilisateur. Il ne remplace pas l'avis d'un expert-comptable ou d'un conseiller financier.

## Structure du projet

```
app.py            → Interface Streamlit (pages de saisie et de visualisation)
data_model.py     → Structure de données par défaut d'un projet
compute.py        → Moteur de calcul des états financiers
report_pdf.py      → Génération du rapport PDF (reportlab + matplotlib)
requirements.txt  → Dépendances Python
```
