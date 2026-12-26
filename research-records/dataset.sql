CREATE TABLE datasets (
  rev int PRIMARY KEY,
  instrument text,
  published boolean NOT NULL DEFAULT false
);
CREATE TABLE required (
  rev int REFERENCES datasets,
  file text,
  attempt int NOT NULL,
  expected_bytes int NOT NULL,
  expected_sha text NOT NULL,
  verified boolean NOT NULL DEFAULT false,
  PRIMARY KEY (rev, file)
);
CREATE TABLE jobs (rev int PRIMARY KEY REFERENCES datasets);

INSERT INTO datasets (rev) VALUES (5);
-- The producer fixes these digests and lengths before the transfers start.
INSERT INTO required (rev, file, attempt, expected_bytes, expected_sha) VALUES
  (5, 'trace', 1, 10, '4ca389b90401ab009b1264e1fabaf1b397f94c2da6d2aae30b8d7ae1367e0546'),
  (5, 'calibration', 1, 8, '0bff84195f1c84eb5f8f6accba4c30ce98f05db0497b6e2804f3e60371369585');

-- The manifest is fixed for this revision. Retry only unverified files.
CREATE FUNCTION publish(wanted int) RETURNS void LANGUAGE sql AS $$
  WITH ready AS (
    UPDATE datasets d SET published=true
    WHERE d.rev=wanted AND NOT d.published AND d.instrument IS NOT NULL
      AND EXISTS (SELECT FROM required r WHERE r.rev=d.rev)
      AND NOT EXISTS (SELECT FROM required r WHERE r.rev=d.rev AND NOT r.verified)
    RETURNING rev
  )
  INSERT INTO jobs SELECT rev FROM ready;
$$;
