-- Domaine tontine (chapitre 13) : cercles, membres, tours, cotisations.
-- L'argent du cercle est dans le grand livre, au compte séquestre indiqué par « compte ».

CREATE TABLE cercles (
    id                text PRIMARY KEY,
    nom               text NOT NULL,
    presidente        text NOT NULL REFERENCES clients(id),
    devise            char(3) NOT NULL,
    cotisation        bigint NOT NULL CHECK (cotisation > 0),
    periodicite_jours integer NOT NULL CHECK (periodicite_jours BETWEEN 1 AND 92),
    taille            integer NOT NULL CHECK (taille BETWEEN 2 AND 50),
    mode_ordre        text NOT NULL CHECK (mode_ordre IN ('tirage', 'accord')),
    graine            text,                       -- publiée aux membres : le tirage est vérifiable
    statut            text NOT NULL DEFAULT 'ouverture'
                      CHECK (statut IN ('ouverture', 'en_cours', 'termine')),
    debut             date,
    compte            text NOT NULL UNIQUE,       -- séquestre : SEQ-…
    cree_le           timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE membres (
    cercle           text NOT NULL REFERENCES cercles(id),
    client           text NOT NULL REFERENCES clients(id),
    rang             integer,                     -- tour où ce membre reçoit la cagnotte
    prelevement_auto boolean NOT NULL DEFAULT false,
    rejoint_le       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (cercle, client),
    UNIQUE (cercle, rang)
);

CREATE TABLE tours (
    cercle      text NOT NULL REFERENCES cercles(id),
    numero      integer NOT NULL,
    beneficiaire text NOT NULL REFERENCES clients(id),
    echeance    date NOT NULL,
    statut      text NOT NULL DEFAULT 'ouvert' CHECK (statut IN ('ouvert', 'verse')),
    ecriture    bigint,
    verse_le    timestamptz,
    PRIMARY KEY (cercle, numero)
);

CREATE TABLE cotisations (
    cercle       text NOT NULL,
    tour         integer NOT NULL,
    membre       text NOT NULL REFERENCES clients(id),
    montant      bigint NOT NULL,                 -- dans la devise du cercle
    montant_paye bigint NOT NULL,                 -- dans la devise du membre, frais compris
    devise_payee char(3) NOT NULL,
    ecriture     bigint NOT NULL,
    payee_le     timestamptz NOT NULL DEFAULT now(),
    en_retard    boolean NOT NULL,
    PRIMARY KEY (cercle, tour, membre),
    FOREIGN KEY (cercle, tour) REFERENCES tours(cercle, numero)
);
