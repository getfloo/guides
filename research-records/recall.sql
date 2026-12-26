-- Each ID identifies one immutable revision, including derivative reports.
CREATE TABLE depends_on (output text, input text, PRIMARY KEY (output, input));
CREATE INDEX by_input ON depends_on (input, output);
CREATE TABLE published (report text PRIMARY KEY, rev int NOT NULL);
CREATE TABLE withdrawn (input text PRIMARY KEY);

INSERT INTO depends_on VALUES
  ('run-1','cal-2'), ('run-2','cal-2'), ('run-3','cal-3'),
  ('report-a','run-1'), ('report-a','run-2'),
  ('report-b','report-a'), ('report-c','run-3');
INSERT INTO published VALUES ('report-a',1), ('report-b',2), ('report-c',3);

CREATE VIEW held_reports AS
  WITH RECURSIVE affected(id) AS (
    SELECT input FROM withdrawn
    UNION
    SELECT d.output FROM depends_on d JOIN affected a ON d.input=a.id
  )
  SELECT p.report FROM published p JOIN affected a ON a.id=p.report;
