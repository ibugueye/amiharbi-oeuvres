-- Back-office (chapitre 18) : qui travaille, ce qu'il fait, ce qui attend une validation.

CREATE TABLE operateurs (
    id      text PRIMARY KEY,                      -- identifiant de l'annuaire de l'entreprise
    nom     text NOT NULL,
    role    text NOT NULL CHECK (role IN ('conseiller', 'superviseur', 'finance',
                                          'conformite', 'auditeur')),
    actif   boolean NOT NULL DEFAULT true,
    cree_le timestamptz NOT NULL DEFAULT now()
);

-- Le journal d'audit : toute action d'un opérateur, consultations comprises.
CREATE TABLE actions_internes (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operateur text NOT NULL REFERENCES operateurs(id),
    action    text NOT NULL,
    cible     text,                                 -- client, écriture, demande…
    motif     text NOT NULL,
    detail    jsonb NOT NULL DEFAULT '{}',
    cree_le   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX actions_par_cible ON actions_internes (cible, cree_le);
CREATE TRIGGER immuable BEFORE UPDATE OR DELETE ON actions_internes
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();

-- Les actions au-delà d'un seuil attendent une seconde personne.
CREATE TABLE validations (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    action     text NOT NULL,
    parametres jsonb NOT NULL,
    demandeur  text NOT NULL REFERENCES operateurs(id),
    motif      text NOT NULL,
    etat       text NOT NULL DEFAULT 'en_attente'
               CHECK (etat IN ('en_attente', 'executee', 'refusee')),
    valideur   text REFERENCES operateurs(id),
    CHECK (valideur IS NULL OR valideur <> demandeur),
    cree_le    timestamptz NOT NULL DEFAULT now()
);

-- Restitution d'un envoi fait par erreur : jamais sans l'accord du destinataire.
CREATE TABLE restitutions (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ecriture     bigint NOT NULL UNIQUE,            -- l'envoi d'origine
    expediteur   text NOT NULL REFERENCES clients(id),
    destinataire text NOT NULL REFERENCES clients(id),
    montant      bigint NOT NULL CHECK (montant > 0),
    rendu        bigint NOT NULL DEFAULT 0 CHECK (rendu BETWEEN 0 AND montant),
    etat         text NOT NULL DEFAULT 'demandee'
                 CHECK (etat IN ('demandee', 'partielle', 'rendue', 'refusee', 'escaladee')),
    ouverte_par  text NOT NULL REFERENCES operateurs(id),
    echeance     timestamptz NOT NULL,
    cree_le      timestamptz NOT NULL DEFAULT now()
);
