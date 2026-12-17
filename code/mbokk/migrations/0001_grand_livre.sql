-- Grand livre en partie double de Mbokk (chapitre 9).
-- Montants en unités entières de la devise : 1 F CFA, ou 1 centime d'euro.

CREATE TABLE comptes (
    code      text PRIMARY KEY,
    libelle   text NOT NULL,
    devise    char(3) NOT NULL CHECK (devise IN ('XOF', 'XAF', 'EUR')),
    nature    text NOT NULL CHECK (nature IN ('passif', 'actif', 'produit')),
    client    boolean NOT NULL DEFAULT false,  -- portefeuille d'un client : jamais négatif
    ferme     boolean NOT NULL DEFAULT false,
    ouvert_le timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ecritures (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cle        text NOT NULL UNIQUE,            -- clé d'idempotence fournie par l'appelant
    empreinte  text NOT NULL,                   -- résumé du contenu de la demande
    libelle    text NOT NULL,
    annule     bigint UNIQUE REFERENCES ecritures(id),  -- une écriture ne s'annule qu'une fois
    horodatage timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE lignes (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ecriture_id bigint NOT NULL REFERENCES ecritures(id),
    compte      text NOT NULL REFERENCES comptes(code),
    debit       bigint NOT NULL DEFAULT 0 CHECK (debit >= 0),
    credit      bigint NOT NULL DEFAULT 0 CHECK (credit >= 0),
    horodatage  timestamptz NOT NULL DEFAULT now(),  -- copie de celui de l'écriture
    CHECK ((debit = 0) <> (credit = 0))
);
CREATE INDEX lignes_par_compte ON lignes (compte, horodatage, id);
CREATE INDEX lignes_par_ecriture ON lignes (ecriture_id);

-- 1. Rien ne s'efface, rien ne se modifie.
CREATE FUNCTION interdire_modification() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'Table % : une écriture ne se modifie ni ne se supprime', TG_TABLE_NAME;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER immuable BEFORE UPDATE OR DELETE ON ecritures
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();
CREATE TRIGGER immuable BEFORE UPDATE OR DELETE ON lignes
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();
CREATE TRIGGER immuable_vidage BEFORE TRUNCATE ON lignes
  FOR EACH STATEMENT EXECUTE FUNCTION interdire_modification();
CREATE TRIGGER immuable_vidage BEFORE TRUNCATE ON ecritures
  FOR EACH STATEMENT EXECUTE FUNCTION interdire_modification();

-- 2. D'un compte, seuls le libellé et la fermeture peuvent changer.
CREATE FUNCTION proteger_compte() RETURNS trigger AS $$
BEGIN
  IF (NEW.code, NEW.devise, NEW.nature, NEW.client, NEW.ouvert_le)
     IS DISTINCT FROM (OLD.code, OLD.devise, OLD.nature, OLD.client, OLD.ouvert_le) THEN
    RAISE EXCEPTION 'Compte % : seuls le libellé et la fermeture se modifient', OLD.code;
  END IF;
  RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER compte_protege BEFORE UPDATE ON comptes
  FOR EACH ROW EXECUTE FUNCTION proteger_compte();
CREATE TRIGGER compte_non_supprime BEFORE DELETE ON comptes
  FOR EACH ROW EXECUTE FUNCTION interdire_modification();

-- 3. Chaque écriture est équilibrée, devise par devise, et a au moins deux lignes.
--    Vérifié au moment de valider la transaction, quand toutes les lignes sont là.
CREATE FUNCTION verifier_ecriture() RETURNS trigger AS $$
DECLARE
  -- Sur lignes, on veut ecriture_id ; sur ecritures, id.
  eid bigint := coalesce((to_jsonb(NEW) ->> 'ecriture_id')::bigint, (to_jsonb(NEW) ->> 'id')::bigint);
BEGIN
  IF (SELECT count(*) FROM lignes WHERE ecriture_id = eid) < 2 THEN
    RAISE EXCEPTION 'Écriture % : il faut au moins deux lignes', eid;
  END IF;
  IF EXISTS (
    SELECT 1 FROM lignes l JOIN comptes c ON c.code = l.compte
    WHERE l.ecriture_id = eid
    GROUP BY c.devise HAVING sum(l.debit) <> sum(l.credit)
  ) THEN
    RAISE EXCEPTION 'Écriture % déséquilibrée', eid;
  END IF;
  RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER equilibre AFTER INSERT ON lignes
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION verifier_ecriture();
CREATE CONSTRAINT TRIGGER au_moins_deux_lignes AFTER INSERT ON ecritures
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION verifier_ecriture();
