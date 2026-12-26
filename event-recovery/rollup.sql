CREATE TABLE events(customer int, id int, day int NOT NULL, PRIMARY KEY(customer,id));
CREATE TABLE daily(customer int, day int, hits bigint NOT NULL DEFAULT 0,
                   rev bigint NOT NULL, dirty boolean NOT NULL,
                   PRIMARY KEY(customer,day));

CREATE FUNCTION mark_day(int,int) RETURNS void LANGUAGE sql AS $$
  INSERT INTO daily(customer,day,rev,dirty) VALUES ($1,$2,1,true)
  ON CONFLICT(customer,day) DO UPDATE SET rev=daily.rev+1,dirty=true;
$$;

-- The job and source write commit together. The customer ID never changes.
CREATE FUNCTION changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP='INSERT' THEN
    PERFORM mark_day(NEW.customer,NEW.day);
  ELSIF TG_OP='DELETE' THEN
    PERFORM mark_day(OLD.customer,OLD.day);
  ELSE
    IF NEW.customer <> OLD.customer THEN RAISE EXCEPTION 'customer changed'; END IF;
    IF OLD.day <> NEW.day THEN
      PERFORM mark_day(NEW.customer,least(OLD.day,NEW.day));
      PERFORM mark_day(NEW.customer,greatest(OLD.day,NEW.day));
    END IF;
  END IF;
  RETURN NULL;
END $$;
CREATE TRIGGER mark_change AFTER INSERT OR UPDATE OR DELETE ON events
FOR EACH ROW EXECUTE FUNCTION changed();

-- Read the count and revision in one snapshot. Retain the marker row so
-- the revision cannot reset when the last event leaves a day.
CREATE FUNCTION stage_day(int,int) RETURNS TABLE(version bigint, n bigint)
LANGUAGE sql STABLE AS $$
  SELECT rev,(SELECT count(*) FROM events WHERE customer=$1 AND day=$2)
  FROM daily WHERE customer=$1 AND day=$2 AND dirty;
$$;
CREATE FUNCTION publish_day(int,int,bigint,bigint) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
  UPDATE daily SET hits=$4,dirty=false
  WHERE customer=$1 AND day=$2 AND rev=$3 AND dirty;
  RETURN FOUND;
END $$;
CREATE FUNCTION refresh_day(int,int) RETURNS boolean LANGUAGE plpgsql AS $$
DECLARE staged record;
BEGIN
  SELECT * INTO staged FROM stage_day($1,$2);
  IF NOT FOUND THEN RETURN false; END IF;
  RETURN publish_day($1,$2,staged.version,staged.n);
END $$;

INSERT INTO events VALUES (7,11,1),(8,11,1);
DO $$ BEGIN PERFORM refresh_day(8,1); END $$;
