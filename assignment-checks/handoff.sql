CREATE TABLE phones (ext integer PRIMARY KEY, revision integer NOT NULL);
CREATE TABLE assignments (
    ext integer REFERENCES phones, staff integer NOT NULL,
    span daterange NOT NULL CHECK (NOT isempty(span) AND NOT lower_inf(span)),
    EXCLUDE USING gist (int4range(ext,ext,'[]') WITH &&, span WITH &&)
);
CREATE TABLE changes (
    ext integer REFERENCES phones, request_id text, expected integer NOT NULL,
    old_day date NOT NULL, new_day date NOT NULL, result integer NOT NULL,
    PRIMARY KEY(ext, request_id)
);
INSERT INTO phones VALUES (412, 7);
INSERT INTO assignments VALUES
    (412,1,'[2027-01-01,2027-04-01)'),
    (412,2,'[2027-04-01,2027-05-01)'),
    (412,3,'[2027-05-01,)');

-- This example postpones a future change. All writers lock the same phone first.
CREATE FUNCTION postpone(phone int, token text, version int, from_day date, to_day date)
RETURNS int LANGUAGE plpgsql AS $$
DECLARE
    current_rev int;
    receipt changes;
    prior assignments;
    following assignments;
BEGIN
    SELECT revision INTO STRICT current_rev FROM phones WHERE ext=phone FOR UPDATE;
    SELECT * INTO receipt FROM changes WHERE ext=phone AND request_id=token;
    IF FOUND THEN
        IF (receipt.expected,receipt.old_day,receipt.new_day)
           IS DISTINCT FROM (version,from_day,to_day) THEN
            RAISE EXCEPTION 'changed request' USING ERRCODE='P4001';
        END IF;
        RETURN receipt.result;
    END IF;
    IF current_rev IS DISTINCT FROM version THEN
        RAISE EXCEPTION 'stale edit' USING ERRCODE='P4002';
    END IF;
    SELECT * INTO STRICT prior FROM assignments
        WHERE ext=phone AND upper(span)=from_day;
    SELECT * INTO STRICT following FROM assignments
        WHERE ext=phone AND lower(span)=from_day;
    IF to_day IS NULL OR to_day <= from_day OR NOT (following.span @> to_day) THEN
        RAISE EXCEPTION 'would remove or invert an assignment' USING ERRCODE='P4003';
    END IF;
    -- Shorten first so the exclusion constraint stays valid at every statement.
    UPDATE assignments SET span=daterange(to_day,upper(span))
        WHERE ext=phone AND span=following.span;
    UPDATE assignments SET span=daterange(lower(span),to_day)
        WHERE ext=phone AND span=prior.span;
    UPDATE phones SET revision=revision+1 WHERE ext=phone RETURNING revision INTO current_rev;
    INSERT INTO changes VALUES (phone,token,version,from_day,to_day,current_rev);
    RETURN current_rev;
END $$;
