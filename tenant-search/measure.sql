SET ROLE reader;
SELECT count(*), count(*) FILTER (WHERE tenant<>1 OR id>1000) FROM trial.TBL;
SELECT count(*) FROM trial.TBL WHERE tenant=2;
SET enable_seqscan=off;
DO $$
DECLARE
  q int; rep int; ids int[]; started timestamptz; elapsed numeric; plan json;
  query text;
BEGIN
  FOR rep IN 0..10 LOOP
    FOR j IN 0..19 LOOP
      q := (j + rep*7) % 20;
      query := format($query$SELECT id FROM trial.TBL WHERE tenant=1
        ORDER BY v <-> '[%s,0,0,0]'::vector LIMIT 10$query$,q*2000);
      IF rep=0 THEN
        EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || query INTO plan;
        RAISE NOTICE 'PLAN %',replace(plan::text,chr(10),' ');
      ELSE
        started := clock_timestamp();
        EXECUTE 'SELECT ARRAY(' || query || ')' INTO ids;
        elapsed := 1000*extract(epoch FROM clock_timestamp()-started);
        RAISE NOTICE 'SAMPLE %',json_build_array(q,ids,elapsed);
      END IF;
    END LOOP;
  END LOOP;
END $$;
