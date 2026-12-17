-- Domaine paiements (chapitre 11) : envois vers les autres établissements, par les rails.

CREATE TABLE paiements (
    id                   text PRIMARY KEY,   -- notre référence, transmise au rail à chaque essai
    client               text NOT NULL REFERENCES clients(id),
    rail                 text NOT NULL CHECK (rail IN ('PISPI', 'GIMACPAY', 'SEPA_INST')),
    devise               char(3) NOT NULL,
    montant              bigint NOT NULL CHECK (montant > 0),
    frais                bigint NOT NULL CHECK (frais >= 0),
    beneficiaire         text NOT NULL,      -- alias (téléphone) ou IBAN
    nom_beneficiaire     text NOT NULL,
    etat                 text NOT NULL DEFAULT 'cree' CHECK (etat IN
                         ('cree', 'reserve', 'envoye', 'confirme', 'echoue', 'annule')),
    reference_rail       text,
    motif                text,
    tentatives           integer NOT NULL DEFAULT 0,
    prochain_essai       timestamptz NOT NULL DEFAULT now(),
    a_examiner           boolean NOT NULL DEFAULT false,
    ecriture_reservation bigint,
    ecriture_finale      bigint,
    cree_le              timestamptz NOT NULL DEFAULT now(),
    maj_le               timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX paiements_a_traiter ON paiements (prochain_essai)
    WHERE etat IN ('cree', 'reserve', 'envoye', 'echoue');
CREATE INDEX paiements_par_client ON paiements (client, rail, cree_le);

-- L'histoire de chaque paiement, transition par transition.
CREATE TABLE paiements_evenements (
    id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    paiement text NOT NULL REFERENCES paiements(id),
    de       text NOT NULL,
    vers     text NOT NULL,
    detail   text NOT NULL DEFAULT '',
    moment   timestamptz NOT NULL DEFAULT now()
);

-- Les fonds reçus d'autres établissements. La clé primaire rend chaque réception unique.
CREATE TABLE receptions (
    rail      text NOT NULL,
    reference text NOT NULL,
    client    text REFERENCES clients(id),
    montant   bigint NOT NULL CHECK (montant > 0),
    statut    text NOT NULL CHECK (statut IN ('creditee', 'rejetee')),
    motif     text,
    ecriture  bigint,
    recue_le  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (rail, reference)
);
