-- Domaine portefeuilles (chapitre 10) : les clients, les agents, les demandes de retrait.
-- L'argent n'est pas ici : il est dans le grand livre, au compte indiqué par « compte ».

CREATE TABLE clients (
    id        text PRIMARY KEY,                   -- identifiant court, par exemple C-7Q2K9MXA
    telephone text NOT NULL UNIQUE,               -- format international : +221771234567
    nom       text NOT NULL,
    niveau    smallint NOT NULL DEFAULT 1 CHECK (niveau BETWEEN 1 AND 3),
    ppe       boolean NOT NULL DEFAULT false,     -- personne politiquement exposée
    agent     boolean NOT NULL DEFAULT false,
    statut    text NOT NULL DEFAULT 'actif' CHECK (statut IN ('actif', 'suspendu', 'ferme')),
    compte    text NOT NULL UNIQUE,               -- code du portefeuille dans le grand livre
    cree_le   timestamptz NOT NULL DEFAULT now()
);

-- Chaque changement de niveau ou de statut laisse une trace.
CREATE TABLE journal_clients (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client    text NOT NULL REFERENCES clients(id),
    evenement text NOT NULL,
    detail    jsonb NOT NULL DEFAULT '{}',
    auteur    text NOT NULL,
    moment    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE demandes_retrait (
    id        text PRIMARY KEY,
    agent     text NOT NULL REFERENCES clients(id),
    client    text NOT NULL REFERENCES clients(id),
    montant   bigint NOT NULL CHECK (montant > 0),
    statut    text NOT NULL DEFAULT 'en_attente'
              CHECK (statut IN ('en_attente', 'confirmee', 'expiree')),
    ecriture  bigint,                              -- écriture du grand livre, une fois confirmée
    expire_le timestamptz NOT NULL,
    cree_le   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX demandes_par_client ON demandes_retrait (client, statut);
