-- Accès et canaux (chapitre 14) : appareils enregistrés, codes secrets, codes à usage
-- unique envoyés par SMS, anti-rejeu, langue préférée.

CREATE TABLE appareils (
    id                 text PRIMARY KEY,
    client             text NOT NULL REFERENCES clients(id),
    cle                bytea NOT NULL,          -- clé de signature ; chiffrée par le coffre en production
    nom                text NOT NULL,
    actif              boolean NOT NULL DEFAULT true,
    quarantaine_jusqua timestamptz,             -- nouvel appareil : pas d'opération sensible avant
    cree_le            timestamptz NOT NULL DEFAULT now(),
    dernier_usage      timestamptz
);
CREATE INDEX appareils_par_client ON appareils (client) WHERE actif;

CREATE TABLE codes_secrets (
    client  text PRIMARY KEY REFERENCES clients(id),
    sel     bytea NOT NULL,
    hache   bytea NOT NULL,
    echecs  integer NOT NULL DEFAULT 0
);

CREATE TABLE codes_sms (
    telephone  text PRIMARY KEY,
    hache      text NOT NULL,
    expire_le  timestamptz NOT NULL,
    essais     integer NOT NULL DEFAULT 0,
    envoyes    integer NOT NULL DEFAULT 1,      -- dans l'heure en cours
    fenetre_le timestamptz NOT NULL DEFAULT now()
);

-- Un nonce ne sert qu'une fois par appareil. Les plus anciens se purgent.
CREATE TABLE nonces (
    appareil text NOT NULL,
    nonce    text NOT NULL,
    vu_le    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (appareil, nonce)
);

-- Passerelle SMS simulée : les messages « envoyés » attendent ici.
CREATE TABLE sms_sortants (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    telephone text NOT NULL,
    texte     text NOT NULL,
    cree_le   timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE clients ADD COLUMN langue text NOT NULL DEFAULT 'fr' CHECK (langue IN ('fr', 'wo'));

-- Sessions USSD : la passerelle peut renvoyer la même saisie ; on renvoie alors
-- la même réponse, sans refaire l'opération.
CREATE TABLE sessions_ussd (
    id        text PRIMARY KEY,
    telephone text NOT NULL,
    donnees   jsonb NOT NULL DEFAULT '{}',
    maj_le    timestamptz NOT NULL DEFAULT now()
);
