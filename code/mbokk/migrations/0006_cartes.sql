-- Domaine cartes (chapitre 12) : cartes virtuelles prépayées reliées au portefeuille.
-- Mbokk ne stocke jamais le numéro de carte : il est chez le processeur, qui renvoie un jeton.

CREATE TABLE cartes (
    id                text PRIMARY KEY,
    client            text NOT NULL REFERENCES clients(id),
    jeton             text NOT NULL UNIQUE,      -- référence de la carte chez le processeur
    derniers_chiffres char(4) NOT NULL,          -- pour l'affichage : « •••• 4242 »
    expire_fin        date NOT NULL,             -- dernier jour de validité
    statut            text NOT NULL DEFAULT 'active'
                      CHECK (statut IN ('active', 'bloquee', 'fermee')),
    plafond_jour      bigint NOT NULL CHECK (plafond_jour > 0),
    en_ligne          boolean NOT NULL DEFAULT true,   -- achats sur Internet autorisés
    etranger          boolean NOT NULL DEFAULT false,  -- achats hors de la zone autorisés
    cree_le           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX cartes_par_client ON cartes (client);

CREATE TABLE autorisations (
    id               text PRIMARY KEY,            -- identifiant donné par le processeur
    carte            text NOT NULL REFERENCES cartes(id),
    montant          bigint NOT NULL CHECK (montant > 0),   -- en devise du portefeuille
    frais            bigint NOT NULL DEFAULT 0,
    montant_origine  bigint NOT NULL,             -- montant chez le commerçant, en sa devise
    devise_origine   char(3) NOT NULL,
    commercant       text NOT NULL,
    mcc              char(4) NOT NULL,            -- catégorie du commerçant
    pays             char(2) NOT NULL,
    statut           text NOT NULL CHECK (statut IN
                     ('refusee', 'approuvee', 'compensee', 'annulee', 'expiree')),
    motif            text,
    montant_final    bigint,
    ecriture_blocage bigint,
    ecriture_finale  bigint,
    recue_le         timestamptz NOT NULL DEFAULT now(),
    expire_le        timestamptz NOT NULL
);
CREATE INDEX autorisations_par_carte ON autorisations (carte, recue_le);
CREATE INDEX autorisations_a_expirer ON autorisations (expire_le) WHERE statut = 'approuvee';
