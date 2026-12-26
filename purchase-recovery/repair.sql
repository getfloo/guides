CREATE TABLE purchases(
    shop int, id int, buyer int NOT NULL, total int NOT NULL,
    PRIMARY KEY(shop,id)
);
CREATE TABLE items(
    shop int, id int, line int, sku text NOT NULL, cents int NOT NULL CHECK(cents>0),
    PRIMARY KEY(shop,id,line), FOREIGN KEY(shop,id) REFERENCES purchases
);

-- Stable shape for a trusted, reviewed snapshot. Empty or partial orders
-- cannot match a complete order with the same header.
CREATE VIEW bundles AS
SELECT p.*, (
    SELECT jsonb_agg(jsonb_build_array(line,sku,cents) ORDER BY line)
    FROM items i WHERE (i.shop,i.id)=(p.shop,p.id)
) AS lines FROM purchases p;

CREATE FUNCTION repair(int,int,jsonb) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    src bundles%ROWTYPE;
    current_order jsonb;
BEGIN
    src := jsonb_populate_record(NULL::bundles,$3);
    IF (src.shop,src.id) IS DISTINCT FROM ($1,$2) OR
       coalesce(jsonb_array_length(src.lines),0)=0 OR
       (SELECT sum((i->>2)::int) FROM jsonb_array_elements(src.lines) i)
           IS DISTINCT FROM src.total THEN
        RETURN 'invalid';
    END IF;
    INSERT INTO purchases VALUES ($1,$2,src.buyer,src.total) ON CONFLICT DO NOTHING;
    IF FOUND THEN
        INSERT INTO items SELECT $1,$2,(i->>0)::int,i->>1,(i->>2)::int
            FROM jsonb_array_elements(src.lines) i;
        RETURN 'restored';
    END IF;

    -- All edits to order lines also lock this header first.
    PERFORM FROM purchases WHERE shop=$1 AND id=$2 FOR UPDATE;
    SELECT to_jsonb(b) INTO current_order FROM bundles b WHERE shop=$1 AND id=$2;
    IF current_order = $3 THEN RETURN 'already present'; END IF;
    RETURN 'review';
END $$;
