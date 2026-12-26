-- Synthetic points. The server supplies the authorized ledger and source.
CREATE TABLE wallets(ledger int, account int, balance bigint NOT NULL CHECK(balance>=0),
                     PRIMARY KEY(ledger,account));
CREATE TABLE transfers(
    ledger int, request int, src int NOT NULL, dst int NOT NULL,
    amount bigint NOT NULL CHECK(amount>0), CHECK(src<>dst),
    PRIMARY KEY(ledger,request),
    FOREIGN KEY(ledger,src) REFERENCES wallets,
    FOREIGN KEY(ledger,dst) REFERENCES wallets
);
INSERT INTO wallets VALUES (1,1,1000),(1,2,0),(1,3,0),(2,1,500),(2,2,0);

CREATE FUNCTION move(int,int,int,int,bigint) RETURNS text LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM wallets WHERE ledger=$1 AND account IN ($3,$4) ORDER BY account FOR UPDATE;
    INSERT INTO transfers VALUES ($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        IF EXISTS (SELECT FROM transfers WHERE (ledger,request,src,dst,amount)=($1,$2,$3,$4,$5))
        THEN RETURN 'replay'; END IF;
        RETURN 'conflict';
    END IF;
    UPDATE wallets SET balance=balance-$5 WHERE ledger=$1 AND account=$3;
    UPDATE wallets SET balance=balance+$5 WHERE ledger=$1 AND account=$4;
    RETURN 'posted';
END $$;

CREATE VIEW journal AS
    SELECT ledger,request,src AS account,-amount AS delta FROM transfers
    UNION ALL SELECT ledger,request,dst,amount FROM transfers;
