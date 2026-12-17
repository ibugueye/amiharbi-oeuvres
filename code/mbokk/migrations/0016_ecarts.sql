-- Registre des écarts de conformité (chapitre 21) : ce qui ne va pas, et sa correction.

CREATE TABLE ecarts (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    titre        text NOT NULL,
    origine      text NOT NULL CHECK (origine IN ('interne', 'audit', 'mission', 'incident')),
    gravite      smallint NOT NULL CHECK (gravite BETWEEN 1 AND 3),    -- 1 = la plus grave
    constat      text NOT NULL,
    cause        text NOT NULL,
    plan         text NOT NULL,
    responsable  text NOT NULL,
    echeance     date NOT NULL,
    constate_par text NOT NULL REFERENCES operateurs(id),
    constate_le  timestamptz NOT NULL DEFAULT now(),
    clos_le      timestamptz,
    clos_par     text REFERENCES operateurs(id),
    preuve       text,
    CHECK ((clos_le IS NULL) = (preuve IS NULL))
);
