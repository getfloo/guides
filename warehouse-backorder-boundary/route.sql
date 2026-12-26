-- Synthetic one-SKU orders. Each call runs inside the caller's transaction.
SET plpgsql.check_asserts = on;
CREATE TABLE stock (
  site text, sku text, on_hand integer NOT NULL, held integer NOT NULL,
  available integer GENERATED ALWAYS AS (on_hand - held) STORED,
  PRIMARY KEY(site,sku), CHECK (held BETWEEN 0 AND on_hand)
);
INSERT INTO stock VALUES ('East','hat',5,0), ('West','hat',4,0), ('Small','hat',1,0);
CREATE TABLE lines (
  shop text, order_no int, line_no int, sku text NOT NULL, initial_site text NOT NULL,
  qty int NOT NULL CHECK(qty>0), site text NOT NULL, rev int NOT NULL DEFAULT 1,
  parcel text, PRIMARY KEY(shop,order_no,line_no), FOREIGN KEY(site,sku) REFERENCES stock
);

CREATE FUNCTION reserve(s text, o int, n int, item text, first_site text, units int)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE l lines;
BEGIN
  INSERT INTO lines(shop,order_no,line_no,sku,initial_site,qty,site)
    VALUES(s,o,n,item,first_site,units,first_site) ON CONFLICT DO NOTHING;
  IF NOT FOUND THEN
    SELECT * INTO STRICT l FROM lines WHERE (shop,order_no,line_no)=(s,o,n);
    IF (l.sku,l.initial_site,l.qty) IS DISTINCT FROM (item,first_site,units) THEN
      RETURN 'conflict';
    END IF;
    RETURN 'duplicate';
  END IF;
  UPDATE stock SET held=held+units
    WHERE site=first_site AND sku=item AND available>=units;
  IF NOT FOUND THEN RAISE EXCEPTION 'insufficient stock'; END IF;
  RETURN 'held';
END $$;

-- The verified old warehouse has confirmed it stopped work on this revision.
-- A timeout alone must never cause this call. A failure leaves the original
-- hold in place for reconciliation. No outbound warehouse requests here.
CREATE FUNCTION move_after_release(s text,o int,n int,old_site text,v int,dest text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE l lines;
BEGIN
  SELECT * INTO STRICT l FROM lines WHERE (shop,order_no,line_no)=(s,o,n) FOR UPDATE;
  IF (l.site,l.rev) IS DISTINCT FROM (old_site,v) OR l.parcel IS NOT NULL
    OR dest=old_site THEN RETURN 'stale'; END IF;
  PERFORM site FROM stock WHERE site IN (old_site,dest) AND sku=l.sku
    ORDER BY site FOR UPDATE;
  UPDATE stock SET held=held+l.qty
    WHERE site=dest AND sku=l.sku AND available>=l.qty;
  IF NOT FOUND THEN RETURN 'review'; END IF;
  UPDATE stock SET held=held-l.qty WHERE site=old_site AND sku=l.sku;
  UPDATE lines SET site=dest,rev=rev+1 WHERE (shop,order_no,line_no)=(s,o,n);
  RETURN 'moved';
END $$;

CREATE FUNCTION ship(s text,o int,n int,origin text,v int,p text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE l lines;
BEGIN
  SELECT * INTO STRICT l FROM lines WHERE (shop,order_no,line_no)=(s,o,n) FOR UPDATE;
  IF (l.site,l.rev) IS DISTINCT FROM (origin,v) THEN RETURN 'stale'; END IF;
  IF p IS NULL OR btrim(p)='' THEN RETURN 'conflict'; END IF;
  IF l.parcel IS NOT NULL THEN
    RETURN CASE WHEN l.parcel=p THEN 'duplicate' ELSE 'conflict' END;
  END IF;
  UPDATE stock SET on_hand=on_hand-l.qty, held=held-l.qty
    WHERE site=l.site AND sku=l.sku;
  UPDATE lines SET parcel=p WHERE (shop,order_no,line_no)=(s,o,n);
  RETURN 'shipped';
END $$;

DO $$
BEGIN
  -- The webhook and nightly import have different delivery IDs.
  ASSERT reserve('shop-a',42,1,'hat','East',2)='held';
  ASSERT reserve('shop-a',42,1,'hat','East',2)='duplicate';
  ASSERT reserve('shop-a',42,1,'hat','East',3)='conflict';
  ASSERT reserve('shop-b',42,1,'hat','East',1)='held';
  ASSERT (SELECT available=2 FROM stock WHERE site='East');
  ASSERT move_after_release('shop-a',42,1,'East',1,'Small')='review';
  ASSERT (SELECT held=0 FROM stock WHERE site='Small');
  ASSERT (SELECT held=3 FROM stock WHERE site='East');
  ASSERT move_after_release('shop-a',42,1,'East',1,'West')='moved';
  ASSERT move_after_release('shop-a',42,1,'East',1,'West')='stale';
  ASSERT ship('shop-a',42,1,'East',1,'late')='stale';
  ASSERT (SELECT (on_hand,held,available)=(4,2,2) FROM stock WHERE site='West');
  ASSERT ship('shop-a',42,1,'West',2,'P9')='shipped';
  ASSERT move_after_release('shop-a',42,1,'West',2,'East')='stale';
END $$;
