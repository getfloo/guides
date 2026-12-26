CREATE TABLE expected(suite int, sample int, PRIMARY KEY(suite,sample));
CREATE TABLE runs(id int PRIMARY KEY, suite int NOT NULL, metric int NOT NULL);
CREATE TABLE scores(
    run int REFERENCES runs, sample int, score int NOT NULL CHECK(score BETWEEN 0 AND 100),
    PRIMARY KEY(run,sample)
);
INSERT INTO expected SELECT 5,n FROM generate_series(1,4) n;
INSERT INTO runs VALUES(1,5,1),(2,5,1),(3,5,2),(4,6,1);
INSERT INTO scores VALUES (1,1,70),(1,2,90),(2,1,75),(2,3,100);

-- Publish the expected rows and both visible scores together. Run IDs and
-- suite revisions are fixed. Missing scores stay null.
CREATE TABLE frozen(
    baseline int, candidate int, suite int, metric int, sample int, a int, b int,
    PRIMARY KEY(baseline,candidate,sample)
);
CREATE FUNCTION freeze(int,int) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO frozen
    SELECT x.id,y.id,x.suite,x.metric,e.sample,l.score,r.score
    FROM runs x JOIN runs y USING(suite,metric) JOIN expected e USING(suite)
    LEFT JOIN scores l ON (l.run,l.sample)=(x.id,e.sample)
    LEFT JOIN scores r ON (r.run,r.sample)=(y.id,e.sample)
    WHERE x.id=$1 AND y.id=$2;
    IF NOT FOUND THEN RAISE EXCEPTION 'no common manifest'; END IF;
END $$;
