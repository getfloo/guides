CREATE TABLE jobs (
    id int PRIMARY KEY, device text NOT NULL, document text NOT NULL,
    state text NOT NULL DEFAULT 'queued'
        CHECK (state IN ('queued','claimed','uncertain','accepted')),
    attempt int NOT NULL DEFAULT 0,
    lease_until timestamptz,
    token text UNIQUE
);
INSERT INTO jobs(id,device,document)
    VALUES (1,'north','label-a-v3'), (2,'south','label-b-v1');

CREATE FUNCTION claim() RETURNS TABLE (job_id int, generation int) LANGUAGE sql AS $$
    WITH next AS (
        SELECT id FROM jobs
        WHERE state='queued' OR (state='claimed' AND lease_until <= clock_timestamp())
        ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1
    )
    UPDATE jobs j SET state='claimed', attempt=j.attempt+1,
        lease_until=clock_timestamp()+interval '5 minutes'
    FROM next WHERE next.id=j.id RETURNING j.id,j.attempt;
$$;

-- Commit an intent before the one permitted send. A lost reply here needs review too.
CREATE FUNCTION prepare_send(job int, generation int, ref text) RETURNS SETOF jobs
LANGUAGE sql AS $$
    UPDATE jobs SET state='uncertain', token=ref
    WHERE id=job AND state='claimed' AND attempt=generation
        AND lease_until > clock_timestamp() AND ref IS NOT NULL
    RETURNING *;
$$;

-- Only the trusted receipt reader calls this after checking the spooler.
CREATE FUNCTION confirm(job int, generation int, ref text, printer text, file_id text)
RETURNS SETOF int LANGUAGE sql AS $$
    UPDATE jobs SET state='accepted'
    WHERE id=job AND state='uncertain' AND attempt=generation AND token=ref
        AND device=printer AND document=file_id
    RETURNING id;
$$;
