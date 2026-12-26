-- Single shop. One line per order in this synthetic example.
CREATE TABLE staff (
  actor text, site text, PRIMARY KEY (actor, site)
);
CREATE TABLE picks (
  site text, order_no int, version int NOT NULL,
  needed int NOT NULL CHECK (needed >= 0),
  allocatable int NOT NULL CHECK (allocatable >= 0),
  owner text,
  PRIMARY KEY (site, order_no),
  CHECK (owner IS NULL OR needed > allocatable)
);
INSERT INTO staff VALUES ('alex','east'), ('bea','east'), ('cam','west');
INSERT INTO picks VALUES ('east',42,1,6,4,NULL), ('west',43,1,5,1,NULL);

-- Supply who from the authenticated request, never from a browser form.
CREATE FUNCTION desk(who text)
RETURNS TABLE (site text, order_no int, version int, missing int, owner text)
LANGUAGE sql STABLE AS $$
  SELECT p.site, p.order_no, p.version, p.needed - p.allocatable, p.owner
  FROM picks p JOIN staff s ON s.site=p.site
  WHERE s.actor=who AND p.needed>p.allocatable
  ORDER BY p.site, p.order_no
$$;

CREATE FUNCTION take_pick(who text, location text, ticket int, seen int)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE item picks%ROWTYPE;
BEGIN
  PERFORM 1 FROM staff WHERE actor=who AND site=location FOR SHARE;
  IF NOT FOUND THEN RETURN 'denied'; END IF;
  SELECT * INTO item FROM picks
    WHERE site=location AND order_no=ticket FOR UPDATE;
  IF NOT FOUND OR item.version<>seen OR item.needed<=item.allocatable THEN
    RETURN 'refresh';
  END IF;
  IF item.owner=who THEN RETURN 'already yours'; END IF;
  IF item.owner IS NOT NULL THEN RETURN 'taken'; END IF;
  UPDATE picks SET owner=who WHERE site=location AND order_no=ticket;
  RETURN 'claimed';
END $$;

-- rev orders authoritative snapshots. A webhook delivery ID is not a revision.
-- Preserve an outstanding assignment while the shortage persists.
CREATE FUNCTION sync_pick(location text, ticket int, rev int, qty int, ready int)
RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
  UPDATE picks SET version=rev, needed=qty, allocatable=ready,
    owner=CASE WHEN qty>ready THEN owner END
  WHERE site=location AND order_no=ticket AND version<rev;
  RETURN FOUND;
END $$;
