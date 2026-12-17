-- Soldes arrêtés chaque nuit (chapitre 9). Ils se recalculent à partir des lignes,
-- ne se modifient jamais, et peuvent être jetés puis recalculés en cas de doute.
CREATE TABLE soldes_arretes (
    compte     text NOT NULL REFERENCES comptes(code),
    jour       date NOT NULL,            -- jour local de la cellule
    debits     bigint NOT NULL,          -- cumul depuis l'ouverture, fin du jour incluse
    credits    bigint NOT NULL,
    calcule_le timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (compte, jour)
);

CREATE TRIGGER immuable BEFORE UPDATE ON soldes_arretes
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();
