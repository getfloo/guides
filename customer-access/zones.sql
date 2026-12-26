CREATE EXTENSION IF NOT EXISTS postgis;
CREATE TABLE stores(
    id int PRIMARY KEY, priority int NOT NULL, stock int NOT NULL CHECK(stock>=0),
    is_open boolean NOT NULL, area geometry(Polygon,4326) NOT NULL CHECK(ST_IsValid(area))
);
-- Two closed polygons share the meridian at 4. One item per order.
INSERT INTO stores VALUES
 (1,1,1,true,ST_MakeEnvelope(0,0,4,4,4326)),
 (2,1,1,true,ST_MakeEnvelope(4,0,8,4,4326)),
 (3,0,9,false,ST_MakeEnvelope(3,1,5,3,4326));
CREATE TABLE bookings(ticket int PRIMARY KEY, address geometry(Point,4326) NOT NULL,
                      store int REFERENCES stores);

CREATE FUNCTION assign(int,geometry) RETURNS int LANGUAGE plpgsql AS $$
DECLARE
    chosen int;
    prior bookings%ROWTYPE;
BEGIN
    -- One trusted order number for one immutable delivery address.
    INSERT INTO bookings VALUES($1,$2,NULL) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        SELECT * INTO STRICT prior FROM bookings WHERE ticket=$1;
        IF NOT ST_Equals(prior.address,$2) THEN RAISE EXCEPTION 'changed address'; END IF;
        RETURN prior.store;
    END IF;
    SELECT id INTO chosen FROM stores
    WHERE is_open AND stock>0 AND ST_Covers(area,$2)
    ORDER BY priority,id LIMIT 1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'no eligible store'; END IF;
    UPDATE stores SET stock=stock-1 WHERE id=chosen;
    UPDATE bookings SET store=chosen WHERE ticket=$1;
    RETURN chosen;
END $$;
