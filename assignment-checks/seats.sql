CREATE TABLE seats (
    id integer PRIMARY KEY, buyer integer NOT NULL, token text NOT NULL,
    held_at timestamptz NOT NULL, paid_by text UNIQUE
);
CREATE TABLE receipts (
    payment text PRIMARY KEY, seat integer NOT NULL REFERENCES seats,
    customer integer NOT NULL, hold text NOT NULL, outcome text NOT NULL
        CHECK (outcome IN ('issue','review'))
);
-- Fixed elapsed time keeps the test short. The hold period remains five minutes.
INSERT INTO seats VALUES (8,10,'old',clock_timestamp()-interval '6 minutes',NULL);

-- One verified payment source, one seller. READ COMMITTED. No network I/O in the transaction.
CREATE FUNCTION settle(ref text, target int, person int, presented text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE saved receipts; decision text; current_seat seats;
BEGIN
    SELECT * INTO STRICT current_seat FROM seats WHERE id=target FOR UPDATE;
    decision := CASE WHEN current_seat.buyer=person AND current_seat.token=presented
        AND current_seat.paid_by IS NULL AND current_seat.held_at+interval '5 minutes'>clock_timestamp()
        THEN 'issue' ELSE 'review' END;
    INSERT INTO receipts VALUES (ref,target,person,presented,decision)
    ON CONFLICT (payment) DO NOTHING;
    IF NOT FOUND THEN
        SELECT * INTO STRICT saved FROM receipts WHERE payment=ref;
        IF (saved.seat,saved.customer,saved.hold) IS DISTINCT FROM (target,person,presented) THEN
            RAISE EXCEPTION 'payment reference reused' USING ERRCODE='P4001';
        END IF;
        RETURN saved.outcome;
    END IF;
    IF decision='issue' THEN UPDATE seats SET paid_by=ref WHERE id=target; END IF;
    RETURN decision;
END $$;
