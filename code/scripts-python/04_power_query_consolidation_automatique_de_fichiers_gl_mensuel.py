# ─────────────────────────────────────────────────────────────────
# Code 59 / Secteur 4 — Python 3
# [▶  Exemple]  Consolidation automatique de fichiers GL mensuels
# Source: 'Contrôle de Gestion & Data Science' — Amiharbi Eyeug
#         github.com/ibugueye/cdg-datascience
# ─────────────────────────────────────────────────────────────────
# ⚠️  2 line(s) below were visually truncated in the source PDF (marked with '…').
#     Search for 'TRUNCATED IN SOURCE PDF' to find them.

// Code M : consolidation N fichiers comptables // S'écrit dans l'Éditeur Power Query > Éditeur avancé

let
    DossierSource =
Excel.CurrentWorkbook(){[Name=Param_Dossier]}[Content]…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually
    ListeFichiers = Folder.Files(DossierSource),
    FichiersXLSX  = Table.SelectRows(ListeFichiers, each Text.EndsWith([Na…  # ⚠️ TRUNCATED IN SOURCE PDF — line was cut off, complete manually

    // Fonction d'extraction avec ajout colonne source
    ExtraireContenu = (fichier) =>
        let
            wb       = Excel.Workbook(fichier[Content], true),
            feuille  = wb{[Item=GL_Export, Kind=Sheet]}[Data],
            typage   = Table.TransformColumnTypes(feuille, {
                         {Date, type date},
                         {Montant, type number},
                         {Compte, type text}
                       }),
