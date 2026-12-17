-- Alertes de fraude et de blanchiment (chapitre 17), selon le processus du chapitre 6.

CREATE TABLE alertes (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client    text NOT NULL REFERENCES clients(id),
    source    text NOT NULL,                    -- regle:compte_de_passage, modele:isolement…
    score     double precision NOT NULL,
    contexte  jsonb NOT NULL,                   -- les variables qui ont déclenché l'alerte
    etat      text NOT NULL DEFAULT 'ouverte'
              CHECK (etat IN ('ouverte', 'en_analyse', 'a_valider', 'classee', 'declaree')),
    analyste  text,
    echeance  timestamptz NOT NULL,             -- délai de traitement selon la gravité
    cree_le   timestamptz NOT NULL DEFAULT now()
);
-- Une seule alerte en cours par client : les signaux suivants s'y ajoutent.
CREATE UNIQUE INDEX une_alerte_en_cours_par_client ON alertes (client)
    WHERE etat IN ('ouverte', 'en_analyse', 'a_valider');

-- Le dossier : chaque étape, qui, pourquoi. Jamais modifié.
CREATE TABLE etapes_alerte (
    alerte  bigint NOT NULL REFERENCES alertes(id),
    etat    text NOT NULL,
    auteur  text NOT NULL,
    motif   text NOT NULL,
    cree_le timestamptz NOT NULL DEFAULT now()
);
CREATE TRIGGER immuable BEFORE UPDATE OR DELETE ON etapes_alerte
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();
