CREATE TEMP TABLE checked ON COMMIT DROP AS
SELECT line_no, external_id, quantity,
  CASE WHEN external_id <> '' AND quantity ~ '^[1-9][0-9]{0,8}$'
       THEN quantity::integer END AS valid_quantity
FROM stage;

INSERT INTO import_rejects (batch_id, line_no, external_id, quantity)
SELECT 'example-file-v1', line_no, external_id, quantity
FROM checked WHERE valid_quantity IS NULL
ON CONFLICT (batch_id, line_no) DO NOTHING;

-- A stable external ID denotes an immutable order in this example.
DO $$
BEGIN
  IF EXISTS (
    SELECT external_id FROM checked WHERE valid_quantity IS NOT NULL
    GROUP BY external_id HAVING count(DISTINCT valid_quantity) > 1
  ) THEN
    RAISE EXCEPTION 'conflicting quantity for immutable external ID';
  END IF;
END
$$;

INSERT INTO orders
SELECT DISTINCT external_id, valid_quantity
FROM checked WHERE valid_quantity IS NOT NULL
ON CONFLICT (external_id) DO NOTHING;

-- Check after INSERT so a concurrent winner at READ COMMITTED is visible.
DO $$
BEGIN
  IF EXISTS (
    SELECT FROM checked c JOIN orders o USING (external_id)
    WHERE c.valid_quantity IS NOT NULL AND c.valid_quantity <> o.quantity
  ) THEN
    RAISE EXCEPTION 'conflicting quantity for immutable external ID';
  END IF;
END
$$;

COMMIT;
