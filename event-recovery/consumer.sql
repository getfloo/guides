-- One externally maintained dashboard. Only accept the next contiguous event
-- in the current source history. The coordinator supplies the epoch.
CREATE TABLE summary(epoch bigint NOT NULL, pos bigint NOT NULL, total bigint NOT NULL);
INSERT INTO summary VALUES (1,2,25);
CREATE FUNCTION apply_delta(bigint,bigint,bigint) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
  UPDATE summary SET pos=$2,total=total+$3 WHERE epoch=$1 AND pos=$2-1;
  RETURN FOUND;
END $$;
