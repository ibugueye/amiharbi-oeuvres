-- Crédit (chapitre 16) : les grilles de score validées et chaque demande notée.

CREATE TABLE grilles_score (
    version     text PRIMARY KEY,
    definition  jsonb NOT NULL,                 -- la grille, telle qu'elle a été validée
    validee_par text NOT NULL,                  -- comité de crédit : jamais une grille anonyme
    active      boolean NOT NULL DEFAULT false,
    cree_le     timestamptz NOT NULL DEFAULT now()
);
-- Une seule grille active à la fois.
CREATE UNIQUE INDEX une_seule_grille_active ON grilles_score (active) WHERE active;

CREATE TABLE demandes_credit (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client     text NOT NULL REFERENCES clients(id),
    montant    bigint NOT NULL CHECK (montant > 0),
    version    text NOT NULL REFERENCES grilles_score(version),
    variables  jsonb NOT NULL,                  -- ce que la grille a vu : rejouable
    score      integer NOT NULL,
    raisons    jsonb NOT NULL,
    decision   text NOT NULL CHECK (decision IN ('acceptee', 'revue', 'refusee')),
    plafond    bigint NOT NULL,                 -- montant maximal proposé (0 si refus)
    cree_le    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX demandes_credit_par_client ON demandes_credit (client, cree_le);

CREATE TRIGGER immuable BEFORE UPDATE OR DELETE ON demandes_credit
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();
