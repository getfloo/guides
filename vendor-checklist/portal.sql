-- One certificate per vendor. The application supplies a verified actor ID.
CREATE TABLE access_list (vendor text, actor text, kind text, PRIMARY KEY(vendor,actor));
INSERT INTO access_list VALUES ('A','Ada','supplier'),('A','Lee','supplier'),
    ('B','Bea','supplier'),('A','Max','reviewer');
CREATE TABLE checklist (vendor text PRIMARY KEY, revision int, state text, due date, contact text);
INSERT INTO checklist VALUES ('A',0,'missing','2027-05-01','Ada');
-- Synthetic immutable upload metadata. No object storage calls.
CREATE TABLE uploads (id int PRIMARY KEY, vendor text, owner_id text, digest bytea, complete boolean);
INSERT INTO uploads VALUES (11,'A','Ada',sha256('first'),true), (12,'A','Lee',sha256('first'),false),
    (13,'A','Lee',sha256('first'),true), (14,'A','Lee',sha256('second'),true),
    (15,'B','Lee',sha256('foreign'),true);
CREATE TABLE documents (vendor text, revision int, upload int UNIQUE REFERENCES uploads,
    PRIMARY KEY(vendor,revision));
CREATE TABLE decisions (vendor text, revision int, reviewer text, digest bytea,
    outcome text, recorded timestamptz DEFAULT clock_timestamp(), PRIMARY KEY(vendor,revision));
CREATE TABLE notices (vendor text, revision int, due date, PRIMARY KEY(vendor,revision,due));

CREATE FUNCTION publish(person text, company text, expected int, object_id int)
RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM access_list WHERE vendor=company AND actor=person AND kind='supplier' FOR SHARE;
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM FROM uploads WHERE id=object_id AND vendor=company AND owner_id=person AND complete;
    IF NOT FOUND THEN RETURN false; END IF;
    UPDATE checklist SET revision=revision+1,state='review'
        WHERE vendor=company AND revision=expected;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO documents VALUES (company,expected+1,object_id);
    RETURN true;
END $$;

-- Resolve the current file on the server. Never return a public storage URL.
CREATE FUNCTION readable(person text, company text) RETURNS SETOF int LANGUAGE sql AS $$
    SELECT d.upload FROM checklist c JOIN documents d USING(vendor,revision)
    JOIN access_list a ON a.vendor=c.vendor
    WHERE c.vendor=company AND a.actor=person AND a.kind IN ('supplier','reviewer');
$$;

CREATE FUNCTION decide(person text, company text, seen int, fingerprint bytea, result text)
RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM access_list WHERE vendor=company AND actor=person AND kind='reviewer' FOR SHARE;
    IF NOT FOUND OR result IS NULL OR result NOT IN ('approved','rejected') THEN RETURN false; END IF;
    UPDATE checklist c SET state=result FROM documents d JOIN uploads u ON d.upload=u.id
        WHERE c.vendor=company AND c.revision=seen AND c.state='review'
          AND d.vendor=c.vendor AND d.revision=c.revision AND u.digest=fingerprint;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO decisions(vendor,revision,reviewer,digest,outcome)
        VALUES (company,seen,person,fingerprint,result);
    RETURN true;
END $$;

CREATE FUNCTION enqueue(today date) RETURNS SETOF text LANGUAGE sql AS $$
    INSERT INTO notices SELECT vendor,revision,due FROM checklist
        WHERE state IN ('missing','rejected') AND due<=today
    ON CONFLICT DO NOTHING RETURNING vendor;
$$;

-- Eligibility at read time only. The caller still needs a deduplicated delivery step.
CREATE VIEW eligible AS SELECT n.vendor,n.revision,n.due,c.contact FROM notices n
    JOIN checklist c USING (vendor,revision,due)
    JOIN access_list a ON a.vendor=c.vendor AND a.actor=c.contact AND a.kind='supplier'
    WHERE c.state IN ('missing','rejected');
