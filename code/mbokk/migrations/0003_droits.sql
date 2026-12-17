-- Deux rôles : celui qui passe les écritures, celui qui ne fait que lire.
-- Le compte de connexion de l'application est membre du premier ; celui de
-- l'équipe d'analyse, du second. Aucun ne peut modifier ou supprimer une ligne.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'grand_livre_ecriture') THEN
    CREATE ROLE grand_livre_ecriture NOLOGIN;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'grand_livre_lecture') THEN
    CREATE ROLE grand_livre_lecture NOLOGIN;
  END IF;
END $$;

GRANT USAGE ON SCHEMA public TO grand_livre_ecriture, grand_livre_lecture;
REVOKE ALL ON comptes, ecritures, lignes, soldes_arretes FROM PUBLIC;

GRANT SELECT, INSERT ON comptes, ecritures, lignes, soldes_arretes TO grand_livre_ecriture;
-- UPDATE sur deux colonnes seulement ; il est aussi nécessaire pour SELECT … FOR UPDATE.
GRANT UPDATE (libelle, ferme) ON comptes TO grand_livre_ecriture;
-- Les soldes arrêtés douteux se jettent pour être recalculés.
GRANT DELETE ON soldes_arretes TO grand_livre_ecriture;

GRANT SELECT ON comptes, ecritures, lignes, soldes_arretes TO grand_livre_lecture;
