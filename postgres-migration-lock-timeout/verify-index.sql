-- Fixture-specific postcondition. Run with psql -X -v ON_ERROR_STOP=1.
-- A read-only snapshot cannot protect against another migration starting later.
DO $check$
DECLARE
    target oid := 'public.receipts_probe'::regclass;
    idx oid := to_regclass('public.receipts_ref');
    expected text := 'CREATE UNIQUE INDEX receipts_ref ON public.receipts_probe USING btree (ref)';
    actual text;
    flags pg_index%ROWTYPE;
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_stat_progress_create_index
        WHERE datid = (SELECT oid FROM pg_database WHERE datname = current_database())
          AND (relid = target OR index_relid = idx)
    ) THEN
        RAISE EXCEPTION 'active build';
    END IF;

    SELECT * INTO flags FROM pg_index WHERE indexrelid = idx;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'missing index';
    END IF;
    actual := pg_get_indexdef(idx);
    RAISE NOTICE 'valid=% ready=% live=% unique=%: %',
        flags.indisvalid, flags.indisready, flags.indislive, flags.indisunique, actual;
    IF flags.indrelid <> target OR actual <> expected THEN
        RAISE EXCEPTION 'wrong definition';
    END IF;
    IF NOT (flags.indisvalid AND flags.indisready AND flags.indislive AND flags.indisunique) THEN
        RAISE EXCEPTION 'unusable index';
    END IF;
END
$check$;
