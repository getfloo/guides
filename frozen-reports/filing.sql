-- One currency pair and expense date. The rate revision is append-only.
CREATE TABLE rates(rev int PRIMARY KEY, recorded timestamptz NOT NULL, rate numeric NOT NULL);
INSERT INTO rates VALUES(1,'2026-04-10 09:00Z',1.10);
CREATE TABLE expenses(line int PRIMARY KEY, eur numeric NOT NULL);
INSERT INTO expenses VALUES(1,10.05),(2,10.05);
CREATE TABLE filings(id int PRIMARY KEY, filed_at timestamptz NOT NULL,
                     rev int NOT NULL REFERENCES rates, rate numeric NOT NULL);
CREATE TABLE filed_lines(id int REFERENCES filings, line int, eur numeric NOT NULL,
                         usd numeric NOT NULL, PRIMARY KEY(id,line));

-- Reserve this immutable report ID and pin the visible revision. The clock
-- values are fixed inputs so the test does not depend on scheduler timing.
CREATE FUNCTION start_report(int) RETURNS void LANGUAGE sql AS $$
    INSERT INTO filings
    SELECT $1,'2026-04-10 12:00Z',rev,rate FROM rates
    WHERE recorded <= '2026-04-10 12:00Z' ORDER BY recorded DESC,rev DESC LIMIT 1
    ON CONFLICT DO NOTHING;
$$;
CREATE FUNCTION post_line(int,int) RETURNS void LANGUAGE sql AS $$
    INSERT INTO filed_lines
    SELECT f.id,e.line,e.eur,round(e.eur*f.rate,2)
    FROM filings f CROSS JOIN expenses e WHERE f.id=$1 AND e.line=$2
    ON CONFLICT DO NOTHING;
$$;
