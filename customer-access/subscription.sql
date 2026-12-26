-- One plan and subscription per customer. A positive wanted - done queues
-- a refresh. The signed event itself never extends a paid period.
CREATE TABLE grants(
    customer text PRIMARY KEY, subscription text NOT NULL UNIQUE, plan text NOT NULL,
    wanted int NOT NULL DEFAULT 0, done int NOT NULL DEFAULT 0,
    attempt int NOT NULL DEFAULT 0, checked int, paid_until int
);
INSERT INTO grants(customer,subscription,plan) VALUES
    ('cus_a','sub_a','basic'),('cus_b','sub_b','plus');
CREATE TABLE receipts(
    event text PRIMARY KEY, customer text NOT NULL REFERENCES grants, kind text NOT NULL,
    resource text NOT NULL
);

CREATE FUNCTION enqueue(e jsonb) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    c text := e#>>'{data,object,customer}';
    kind_id text := e->>'type';
    ref text := e#>>'{data,object,id}';
BEGIN
    INSERT INTO receipts VALUES(e->>'id', c, kind_id, ref) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        IF EXISTS (SELECT FROM receipts WHERE event=e->>'id'
                   AND (customer,kind,resource)=(c,kind_id,ref)) THEN RETURN 'duplicate'; END IF;
        RAISE EXCEPTION 'receipt conflict';
    END IF;
    UPDATE grants SET wanted=wanted+1 WHERE customer=c;
    RETURN 'queued';
END $$;

-- The worker captures wanted and increments attempt before reading current
-- provider state. A later attempt or newer event invalidates the result.
CREATE FUNCTION finish_read(text,int,int,int,int) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    UPDATE grants SET done=$2, checked=$4, paid_until=$5
    WHERE customer=$1 AND wanted=$2 AND attempt=$3;
    RETURN FOUND;
END $$;

-- The app resolves the customer from a verified membership. Times are
-- synthetic minutes provided by the test, never by the browser.
CREATE FUNCTION can_open(text,int) RETURNS boolean LANGUAGE sql AS $$
    SELECT EXISTS (SELECT FROM grants WHERE customer=$1 AND checked<=$2
                   AND $2<checked+10 AND $2<paid_until);
$$;
