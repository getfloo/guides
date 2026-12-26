-- Synthetic ticks come from the test. Use a trusted server clock in an app.
CREATE SEQUENCE lease_ids;
CREATE TABLE customers (
  customer text PRIMARY KEY,
  attempt bigint NOT NULL DEFAULT 0,
  active_job int,
  until_tick int NOT NULL DEFAULT 0
);
CREATE TABLE exports (
  customer text REFERENCES customers,
  job int,
  queued int UNIQUE NOT NULL,
  result text,
  PRIMARY KEY (customer, job)
);
ALTER TABLE customers ADD FOREIGN KEY (customer, active_job)
  REFERENCES exports (customer, job);

INSERT INTO customers (customer) VALUES ('A'), ('B');
INSERT INTO exports (customer, job, queued)
  VALUES ('A',1,1), ('A',2,2), ('A',3,3), ('B',1,4);

CREATE FUNCTION claim(tick int) RETURNS TABLE (owner_id text, job_id int, generation bigint)
LANGUAGE plpgsql AS $$
DECLARE who text;
DECLARE next_job int;
BEGIN
  SELECT c.customer INTO who
    FROM customers c JOIN exports e USING (customer)
   WHERE c.until_tick <= tick AND e.result IS NULL
   ORDER BY e.queued LIMIT 1 FOR UPDATE OF c SKIP LOCKED;
  IF NOT FOUND THEN RETURN; END IF;

  -- Read again under the customer lock with a fresh READ COMMITTED snapshot.
  SELECT e.job INTO next_job FROM exports e
   WHERE e.customer = who AND e.result IS NULL
   ORDER BY e.queued LIMIT 1;
  IF NOT FOUND THEN RETURN; END IF;

  RETURN QUERY UPDATE customers c
     SET active_job = next_job, until_tick = tick + 10, attempt = nextval('lease_ids')
   WHERE c.customer = who
   RETURNING c.customer, c.active_job, c.attempt;
END $$;

CREATE FUNCTION publish(who text, item int, generation bigint, tick int, output text)
RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
  IF output IS NULL THEN RETURN false; END IF;
  UPDATE customers SET active_job = NULL, until_tick = 0
   WHERE customer = who AND active_job = item
     AND attempt = generation AND until_tick > tick;
  IF NOT FOUND THEN RETURN false; END IF;
  UPDATE exports SET result = output
   WHERE customer = who AND job = item AND result IS NULL;
  IF NOT FOUND THEN RAISE EXCEPTION 'inconsistent lease'; END IF;
  RETURN true;
END $$;
