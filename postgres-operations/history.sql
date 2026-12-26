-- Only one reporting event per employee and effective day in this fixture.
CREATE TABLE reporting (
    employee int, event_id text, revision int, learned date NOT NULL,
    effective date NOT NULL, manager int NOT NULL,
    PRIMARY KEY(employee,event_id,revision)
);
INSERT INTO reporting VALUES
    (2,'hire',1,'2027-01-01','2027-01-01',10),
    (2,'merge',1,'2027-04-03','2027-04-01',30),
    (2,'later',1,'2027-05-01','2027-05-01',40);
CREATE FUNCTION boss(person int, on_day date, known_by date) RETURNS int
LANGUAGE sql AS $$
    WITH visible AS (
        SELECT DISTINCT ON (event_id) effective,manager FROM reporting
        WHERE employee=person AND learned<=known_by
        ORDER BY event_id,revision DESC
    )
    SELECT manager FROM visible WHERE effective<=on_day
    ORDER BY effective DESC LIMIT 1;
$$;
