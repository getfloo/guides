-- One synthetic cash report. Each CSV has its own immutable revision.
CREATE TABLE batches (
    revision integer PRIMARY KEY,
    csv bytea NOT NULL,
    digest bytea GENERATED ALWAYS AS (sha256(csv)) STORED,
    UNIQUE (revision,digest)
);
INSERT INTO batches VALUES
    (1,convert_to(E'wire,cents\na,400\nb,600\n','UTF8')),
    (2,convert_to(E'wire,cents\na,450\nb,550\n','UTF8'));

CREATE TABLE approvals (
    revision integer PRIMARY KEY, digest bytea NOT NULL, reviewer text NOT NULL,
    FOREIGN KEY (revision,digest) REFERENCES batches(revision,digest)
);
INSERT INTO approvals SELECT revision,digest,'Max' FROM batches WHERE revision=1;

-- Serialize changes to the current revision and recipient on this row.
-- Each new grant uses a fresh generation, even for the same person.
CREATE TABLE sharing (
    report integer PRIMARY KEY, current_rev integer REFERENCES batches NOT NULL,
    generation integer NOT NULL, recipient text
);
INSERT INTO sharing VALUES (7,1,1,'Lee');
CREATE TABLE deliveries (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    revision integer NOT NULL, digest bytea NOT NULL, generation integer NOT NULL,
    recipient text NOT NULL, receipt text UNIQUE,
    FOREIGN KEY (revision,digest) REFERENCES batches(revision,digest),
    UNIQUE(revision,generation)
);

CREATE FUNCTION queue_notice(rev integer, gen integer, person text)
RETURNS SETOF integer LANGUAGE plpgsql AS $$
DECLARE gate sharing%ROWTYPE;
BEGIN
    SELECT * INTO STRICT gate FROM sharing WHERE report=7 FOR UPDATE;
    IF (gate.current_rev,gate.generation,gate.recipient) IS DISTINCT FROM (rev,gen,person)
       OR person IS NULL THEN RETURN; END IF;
    RETURN QUERY INSERT INTO deliveries(revision,digest,generation,recipient)
        SELECT rev,digest,gen,person FROM approvals WHERE revision=rev
        ON CONFLICT (revision,generation) DO NOTHING RETURNING id;
END $$;

-- The notification carries only an opaque reference in a real service.
-- The test uses sequential IDs and supplies an authenticated user separately.
CREATE FUNCTION download(request_id integer, person text)
RETURNS SETOF bytea LANGUAGE sql AS $$
    SELECT b.csv FROM deliveries d
    JOIN batches b USING(revision,digest)
    JOIN approvals a USING(revision,digest)
    JOIN sharing s ON s.report=7 AND s.current_rev=d.revision
        AND s.generation=d.generation AND s.recipient=d.recipient
    WHERE d.id=request_id AND d.recipient=person;
$$;
