-- One ordered source, one consumer. Reject an event ID reused for other data.
CREATE TABLE received(event int PRIMARY KEY, units int NOT NULL);
CREATE TABLE progress(source text PRIMARY KEY, through_lsn pg_lsn NOT NULL, total bigint NOT NULL);
INSERT INTO progress VALUES('shop','0/0',0);

CREATE FUNCTION apply_batch(position_lsn pg_lsn, batch jsonb) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    row_data jsonb;
    added bigint := 0;
BEGIN
    PERFORM FROM progress WHERE source='shop' FOR UPDATE;
    FOR row_data IN SELECT value FROM jsonb_array_elements(batch) LOOP
        INSERT INTO received VALUES((row_data->>0)::int,(row_data->>1)::int)
        ON CONFLICT DO NOTHING;
        IF FOUND THEN
            added := added+(row_data->>1)::int;
        ELSIF NOT EXISTS (SELECT FROM received
                          WHERE event=(row_data->>0)::int AND units=(row_data->>1)::int) THEN
            RAISE EXCEPTION 'changed event';
        END IF;
    END LOOP;
    UPDATE progress SET through_lsn=greatest(through_lsn,position_lsn), total=total+added
    WHERE source='shop';
END $$;
