-- Événements (chapitre 15) : chaque domaine écrit ses événements dans la même
-- transaction que ses données. Les consommateurs les lisent ensuite, à leur rythme.

CREATE TABLE evenements (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    type    text NOT NULL,                       -- ex. ecriture.passee, client.modifie
    agregat text NOT NULL,                       -- de quoi il s'agit : ecriture, client…
    donnees jsonb NOT NULL,
    xid     xid8 NOT NULL DEFAULT pg_current_xact_id(),   -- transaction qui l'a écrit
    cree_le timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX evenements_par_transaction ON evenements (xid, id);

CREATE TRIGGER immuable BEFORE UPDATE OR DELETE ON evenements
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();

-- Où en est chaque consommateur. Il avance sa position dans la même transaction
-- que ses propres écritures : un événement n'est jamais traité deux fois.
CREATE TABLE curseurs (
    consommateur text PRIMARY KEY,
    dernier_xid  xid8 NOT NULL DEFAULT '0',
    dernier_id   bigint NOT NULL DEFAULT 0
);

-- L'entrepôt d'analyse : des faits pseudonymisés, jamais de nom ni de téléphone.
CREATE SCHEMA entrepot;

CREATE TABLE entrepot.operations (
    ecriture       bigint NOT NULL,
    jour           date NOT NULL,
    heure          smallint NOT NULL,
    type           text NOT NULL,                -- depot, retrait, envoi, cotisation…
    compte_pseudo  text NOT NULL,                -- empreinte du compte, pas le compte
    nature_compte  text NOT NULL,                -- portefeuille ou interne
    devise         char(3) NOT NULL,
    montant        bigint NOT NULL,              -- positif : entrée sur le compte
    PRIMARY KEY (ecriture, compte_pseudo)
);
CREATE INDEX operations_par_jour ON entrepot.operations (jour, type);

-- Le rôle d'écriture du grand livre émet des événements ; il ne les modifie jamais.
GRANT SELECT, INSERT ON evenements TO grand_livre_ecriture;
