CREATE TABLE managers(person integer PRIMARY KEY, team integer NOT NULL);
INSERT INTO managers VALUES (71,1), (72,1), (73,2);
CREATE TABLE workers(id integer PRIMARY KEY);
INSERT INTO workers SELECT generate_series(1,30);
CREATE TABLE shifts (
    id integer PRIMARY KEY, team integer NOT NULL,
    worker integer NOT NULL REFERENCES workers, revision integer NOT NULL DEFAULT 1,
    span tstzrange NOT NULL CHECK (NOT isempty(span)),
    EXCLUDE USING gist (int4range(worker,worker,'[]') WITH &&, span WITH &&)
);
INSERT INTO shifts(id,team,worker,span) VALUES
    (1,1,10,'[2027-05-04 09:00Z,2027-05-04 12:00Z)'),
    (2,1,20,'[2027-05-04 11:00Z,2027-05-04 14:00Z)'),
    (3,1,15,'[2027-05-04 12:00Z,2027-05-04 15:00Z)');
CREATE TABLE decisions (
    shift integer, revision integer, manager integer NOT NULL, assigned integer NOT NULL,
    PRIMARY KEY (shift,revision)
);

-- The API supplies the authenticated manager ID. Every grant change updates this table.
CREATE FUNCTION approve(actor int, target int, expected int, assignee int)
RETURNS int LANGUAGE plpgsql AS $$
DECLARE team_id int; current_shift shifts;
BEGIN
    SELECT team INTO team_id FROM managers WHERE person=actor FOR SHARE;
    SELECT * INTO STRICT current_shift FROM shifts WHERE id=target FOR UPDATE;
    IF team_id IS DISTINCT FROM current_shift.team THEN
        RAISE EXCEPTION 'manager outside team' USING ERRCODE='42501';
    END IF;
    IF current_shift.revision IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'stale shift' USING ERRCODE='P4002';
    END IF;
    UPDATE shifts SET worker=assignee,revision=revision+1 WHERE id=target;
    INSERT INTO decisions VALUES(target,expected+1,actor,assignee);
    RETURN expected+1;
END $$;
