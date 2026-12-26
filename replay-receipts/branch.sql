CREATE TABLE offers(
    id int PRIMARY KEY, revision int NOT NULL, price int NOT NULL CHECK(price>0),
    stock int NOT NULL CHECK(stock>=0)
);
INSERT INTO offers VALUES(1,4,100,10),(2,7,200,5);
CREATE TABLE applied(ticket int PRIMARY KEY, proposal jsonb NOT NULL);

-- The input is a trusted review record, never arbitrary SQL from the agent.
-- Each row carries the product ID, expected price revision and proposed price.
CREATE FUNCTION apply_review(int,jsonb) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    item jsonb;
BEGIN
    INSERT INTO applied VALUES($1,$2) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        IF EXISTS(SELECT FROM applied WHERE ticket=$1 AND proposal=$2)
        THEN RETURN 'replay'; END IF;
        RETURN 'conflict';
    END IF;
    FOR item IN SELECT value FROM jsonb_array_elements($2) ORDER BY (value->>0)::int LOOP
        UPDATE offers SET price=(item->>2)::int,revision=revision+1
        WHERE id=(item->>0)::int AND revision=(item->>1)::int;
        IF NOT FOUND THEN RAISE EXCEPTION 'stale review'; END IF;
    END LOOP;
    RETURN 'applied';
END $$;
