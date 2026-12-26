-- One shipment, two verified legs, contiguous carrier positions starting at 1.
CREATE TABLE tracking(shipment int PRIMARY KEY, leg int, latest bigint,
                      status text, complete_through bigint);
CREATE TABLE scans(shipment int,leg int,event bigint,seq bigint CHECK(seq>0),
                   status text NOT NULL, PRIMARY KEY(shipment,leg,event),
                   UNIQUE(shipment,leg,seq));
INSERT INTO tracking VALUES(51,1,0,'pending',0);
CREATE FUNCTION receive(int,bigint,bigint,text) RETURNS text LANGUAGE plpgsql AS $$
DECLARE current_leg int; prefix bigint;
BEGIN
  SELECT leg,complete_through INTO STRICT current_leg,prefix
  FROM tracking WHERE shipment=51 FOR UPDATE;
  INSERT INTO scans VALUES(51,$1,$2,$3,$4) ON CONFLICT DO NOTHING;
  IF NOT FOUND THEN
    IF EXISTS (SELECT FROM scans WHERE (shipment,leg,event,seq,status)=(51,$1,$2,$3,$4))
    THEN RETURN 'retry'; END IF;
    RETURN 'conflict';
  END IF;
  IF current_leg<>$1 THEN RETURN 'history'; END IF;
  WHILE EXISTS (SELECT FROM scans WHERE shipment=51 AND leg=$1 AND seq=prefix+1) LOOP
    prefix := prefix+1;
  END LOOP;
  UPDATE tracking SET latest=greatest(latest,$3),
      status=CASE WHEN latest<$3 THEN $4 ELSE status END, complete_through=prefix
  WHERE shipment=51 AND leg=$1;
  RETURN 'saved';
END $$;
