-- Corridors entre cellules (chapitre 24) : un envoi, deux grands livres, un identifiant.
-- La table vit dans la cellule de départ, qui pilote l'opération jusqu'au bout.

CREATE TABLE corridors (
    id              text PRIMARY KEY,               -- identifiant commun aux deux cellules
    cellule_arrivee text NOT NULL,
    client          text NOT NULL,                  -- portefeuille débité (cellule de départ)
    beneficiaire    text NOT NULL,                  -- portefeuille crédité (cellule d'arrivée)
    montant_depart  bigint NOT NULL CHECK (montant_depart > 0),   -- unités de la devise de départ
    frais           bigint NOT NULL CHECK (frais >= 0),
    montant_arrivee bigint NOT NULL CHECK (montant_arrivee > 0),
    etat            text NOT NULL DEFAULT 'debite'
                    CHECK (etat IN ('debite', 'credite', 'rembourse')),
    tentatives      integer NOT NULL DEFAULT 0,
    motif           text,
    cree_le         timestamptz NOT NULL DEFAULT now(),
    maj_le          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX corridors_en_cours ON corridors (cree_le) WHERE etat = 'debite';
