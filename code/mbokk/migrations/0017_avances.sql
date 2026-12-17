-- Avance sur encaissements pour les commerçants (chapitre 25).
-- L'argent avancé est celui de l'IMF partenaire ; Mbokk instruit, verse et prélève.
-- Des intérêts courent chaque jour sur le reste, sous le taux de l'usure (24 % l'an).

CREATE TABLE avances (
    id            text PRIMARY KEY,
    commercant    text NOT NULL REFERENCES clients(id),
    montant       bigint NOT NULL CHECK (montant > 0),
    taux_annuel   numeric(5, 4) NOT NULL CHECK (taux_annuel > 0 AND taux_annuel <= 0.24),
    taux          numeric(4, 3) NOT NULL CHECK (taux > 0 AND taux <= 0.25),   -- part prélevée
    principal     bigint NOT NULL CHECK (principal >= 0),     -- reste à rembourser
    interets      bigint NOT NULL DEFAULT 0 CHECK (interets >= 0),   -- courus, non payés
    calcule_le    timestamptz NOT NULL,          -- intérêts courus jusqu'à cet instant
    statut        text NOT NULL DEFAULT 'en_cours'
                  CHECK (statut IN ('en_cours', 'remboursee')),
    accordee_le   timestamptz NOT NULL,
    echeance      date NOT NULL,                  -- au-delà, la conformité et l'IMF regardent
    soldee_le     timestamptz,
    ecriture      bigint NOT NULL,
    CHECK ((statut = 'remboursee') = (principal = 0 AND interets = 0)),
    CHECK ((soldee_le IS NULL) = (statut = 'en_cours'))
);
-- Une seule avance en cours par commerçant : la base l'impose, pas seulement le code.
CREATE UNIQUE INDEX une_avance_en_cours ON avances(commercant) WHERE statut = 'en_cours';

CREATE TABLE encaissements (
    cle          text PRIMARY KEY,                -- clé d'idempotence du paiement
    commercant   text NOT NULL REFERENCES clients(id),
    payeur       text NOT NULL REFERENCES clients(id),
    montant      bigint NOT NULL CHECK (montant > 0),
    commission   bigint NOT NULL CHECK (commission >= 0),
    prelevement  bigint NOT NULL DEFAULT 0 CHECK (prelevement >= 0),
    avance       text REFERENCES avances(id),
    ecriture     bigint NOT NULL,
    le           timestamptz NOT NULL,
    CHECK ((avance IS NULL) = (prelevement = 0))
);
CREATE INDEX encaissements_par_commercant ON encaissements(commercant, le);
