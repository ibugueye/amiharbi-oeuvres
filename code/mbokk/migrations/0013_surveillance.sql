-- Surveillance (chapitre 20) : suspension des sorties, relevés bancaires, incidents.

-- Tant qu'une suspension est active, aucun paiement sortant n'est émis (chapitre 5).
CREATE TABLE suspensions (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    motif      text NOT NULL,
    par        text NOT NULL,                 -- « rapprochement automatique » ou un opérateur
    debut      timestamptz NOT NULL DEFAULT now(),
    levee_le   timestamptz,
    levee_par  text,
    motif_levee text,
    CHECK ((levee_le IS NULL) = (levee_par IS NULL)),
    CHECK (levee_par IS NULL OR levee_par <> par)  -- on ne lève pas sa propre suspension
);

-- Les lignes des relevés de la banque, importées telles quelles.
CREATE TABLE releves_bancaires (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    compte    text NOT NULL,                  -- compte du grand livre, par exemple CANT-XOF
    jour      date NOT NULL,                  -- date de comptabilisation à la banque
    reference text NOT NULL,                  -- référence de la banque
    montant   bigint NOT NULL,                -- positif : crédit sur le compte bancaire
    libelle   text NOT NULL,
    UNIQUE (compte, reference)
);

-- Registre des incidents (chapitre 20) et de leurs suites.
CREATE TABLE incidents (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    titre          text NOT NULL,
    gravite        smallint NOT NULL CHECK (gravite BETWEEN 1 AND 4),   -- 1 = la plus grave
    debut          timestamptz NOT NULL,
    fin            timestamptz,
    clientes_touchees integer,
    fonds_touches  boolean NOT NULL DEFAULT false,
    donnees_touchees boolean NOT NULL DEFAULT false,
    notifie_regulateur_le timestamptz,
    revue_le       timestamptz,                -- revue après incident, sans recherche de coupable
    cree_le        timestamptz NOT NULL DEFAULT now()
);
