BEGIN;
DO $$
BEGIN
    IF current_database() <> 'preview'
        OR NOT EXISTS (SELECT FROM rehearsal WHERE marker='purchase-v2-test')
        OR NOT EXISTS (SELECT FROM receipts WHERE (request,revision,reviewer,cents)=(41,2,5,7400))
    THEN RAISE EXCEPTION 'wrong target or missing fixture'; END IF;
END $$;
ALTER TABLE receipts ADD COLUMN reason text;
-- Old receipts predate the policy. A new insert must state its reason.
ALTER TABLE receipts ADD CONSTRAINT needs_reason
    CHECK (reason IS NOT NULL AND btrim(reason)<>'') NOT VALID;
COMMIT;
