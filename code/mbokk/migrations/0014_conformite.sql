-- Conformité au quotidien (chapitre 21) : calendrier des obligations, réclamations.

CREATE TABLE obligations (
    code         text PRIMARY KEY,
    intitule     text NOT NULL,
    source       text NOT NULL,            -- texte, contrat ou décision interne
    frequence    text NOT NULL CHECK (frequence IN
                 ('quotidienne', 'mensuelle', 'trimestrielle', 'annuelle')),
    delai_jours  integer NOT NULL CHECK (delai_jours >= 0),  -- après la fin de la période
    responsable  text NOT NULL,
    active       boolean NOT NULL DEFAULT true
);

CREATE TABLE occurrences (
    obligation text NOT NULL REFERENCES obligations(code),
    periode    date NOT NULL,              -- premier jour de la période couverte
    echeance   date NOT NULL,
    faite_le   timestamptz,
    par        text,
    preuve     text,                       -- référence du document : dossier, empreinte…
    PRIMARY KEY (obligation, periode),
    CHECK ((faite_le IS NULL) = (preuve IS NULL))
);

CREATE TABLE reclamations (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client           text NOT NULL REFERENCES clients(id),
    canal            text NOT NULL,        -- application, ussd, telephone, agence, courrier
    categorie        text NOT NULL,
    description      text NOT NULL,
    recue_le         timestamptz NOT NULL,
    echeance_accuse  timestamptz NOT NULL,
    echeance_reponse timestamptz NOT NULL,
    accusee_le       timestamptz,
    repondue_le      timestamptz,
    issue            text CHECK (issue IN ('fondee', 'partiellement_fondee', 'non_fondee')),
    reponse          text,
    traitee_par      text,
    contestee_le     timestamptz,          -- la cliente n'est pas d'accord : recours indiqué
    CHECK ((repondue_le IS NULL) = (issue IS NULL))
);
CREATE INDEX reclamations_ouvertes ON reclamations (echeance_reponse) WHERE repondue_le IS NULL;
