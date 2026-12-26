-- Run as the table owner in a disposable local cluster.
CREATE ROLE recorder LOGIN;
CREATE TABLE rehearsal(marker text PRIMARY KEY);
INSERT INTO rehearsal VALUES('purchase-v2-test');
CREATE TABLE receipts(
    request int, revision int, reviewer int NOT NULL, cents int NOT NULL,
    PRIMARY KEY(request,revision)
);
INSERT INTO receipts VALUES(41,2,5,7400);
GRANT INSERT ON receipts TO recorder;
