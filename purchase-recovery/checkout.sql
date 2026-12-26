CREATE TABLE offers(
    shop int, sku int, revision int NOT NULL, cents int NOT NULL,
    stock int NOT NULL CHECK(stock >= 0), active boolean NOT NULL,
    PRIMARY KEY(shop,sku)
);
INSERT INTO offers VALUES (11,7,1,500,2,true),(12,7,1,700,9,true);
CREATE TABLE receipts(
    shop int, buyer int, token text, sku int NOT NULL, revision int NOT NULL,
    cents int, PRIMARY KEY(shop,buyer,token)
);

-- One unit per request. A committed null price records a rejected attempt.
CREATE FUNCTION reserve(int,int,text,int,int) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    prior receipts%ROWTYPE;
    price int;
BEGIN
    INSERT INTO receipts VALUES ($1,$2,$3,$4,$5,NULL) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        SELECT * INTO STRICT prior FROM receipts WHERE (shop,buyer,token)=($1,$2,$3);
        IF (prior.sku,prior.revision) IS DISTINCT FROM ($4,$5) THEN
            RETURN 'conflict';
        END IF;
        price := prior.cents;
    ELSE
        UPDATE offers SET stock=stock-1
        WHERE (shop,sku,revision)=($1,$4,$5) AND active AND stock>0
        RETURNING cents INTO price;
        UPDATE receipts SET cents=price WHERE (shop,buyer,token)=($1,$2,$3);
    END IF;
    RETURN coalesce(price::text,'unavailable');
END $$;
