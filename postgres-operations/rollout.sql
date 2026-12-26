CREATE TABLE rollout (customer int PRIMARY KEY, committed int NOT NULL DEFAULT 0);
INSERT INTO rollout SELECT generate_series(1,600);
SELECT format('CREATE SCHEMA %I; CREATE TABLE %I.orders(id int PRIMARY KEY)', 'c'||customer,'c'||customer)
FROM rollout
\gexec

-- One fixed migration. Each client call is a separate transaction.
CREATE FUNCTION migrate(n int) RETURNS text LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM rollout WHERE customer=n AND committed=0 FOR UPDATE;
    IF NOT FOUND THEN RETURN 'skip'; END IF;
    EXECUTE format('ALTER TABLE %I.orders ADD COLUMN note text','c'||n);
    UPDATE rollout SET committed=committed+1 WHERE customer=n;
    RETURN 'applied';
END $$;

CREATE VIEW mismatch AS
SELECT r.customer FROM rollout r
WHERE r.committed<>1 OR NOT EXISTS (
    SELECT FROM pg_namespace s JOIN pg_class t ON t.relnamespace=s.oid
    JOIN pg_attribute a ON a.attrelid=t.oid
    WHERE s.nspname='c'||r.customer AND t.relname='orders' AND t.relkind='r'
      AND a.attname='note' AND NOT a.attisdropped AND a.atttypid='text'::regtype
      AND NOT a.attnotnull AND NOT a.atthasdef
);

SELECT format('SELECT migrate(%s)',customer) FROM rollout WHERE customer NOT IN (317,318)
\gexec
